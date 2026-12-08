"""中转仓看板 get_board：款号在数据库里筛，超过上限时返回 truncated（审计 v1.3.77 B1）。

用假的 frappe 模块导入 api.py，记录 get_list 的参数。
"""

import importlib
import pathlib
import sys
import types
import unittest
from unittest import mock

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))


def _fake_frappe():
	frappe = types.ModuleType("frappe")
	frappe._ = lambda s, *a: s
	frappe.whitelist = lambda *a, **k: (lambda f: f)
	frappe.has_permission = lambda *a, **k: True
	frappe.get_list = mock.Mock(return_value=[])
	utils = types.ModuleType("frappe.utils")
	utils.cint = lambda v: int(v or 0)
	utils.get_datetime = lambda v: v
	utils.getdate = lambda v: __import__("datetime").date.fromisoformat(str(v)[:10])
	utils.now_datetime = lambda: None
	utils.nowdate = lambda: "2026-12-07"
	utils.escape_html = lambda s: s
	frappe.utils = utils
	return frappe, utils


class BoardApiTests(unittest.TestCase):
	def setUp(self):
		self.frappe, utils = _fake_frappe()
		stubs = {name: types.ModuleType(name) for name in ("transit_warehouse.factory", "transit_warehouse.service", "transit_warehouse.shipment")}
		stubs["transit_warehouse.service"].DISPATCH = "Transit Dispatch"
		stubs["transit_warehouse.service"].RECEIPT = "Transit Receipt"
		stubs["transit_warehouse.service"].PIECE_ARRIVAL = "Transit Piece Arrival"
		self.patch = mock.patch.dict(sys.modules, {"frappe": self.frappe, "frappe.utils": utils, **stubs})
		self.patch.start()
		sys.modules.pop("transit_warehouse.api", None)
		import transit_warehouse

		for name, mod in stubs.items():
			setattr(transit_warehouse, name.rsplit(".", 1)[1], mod)
		self.api = importlib.import_module("transit_warehouse.api")

	def tearDown(self):
		sys.modules.pop("transit_warehouse.api", None)
		self.patch.stop()

	def _row(self, i, style="S1"):
		return {
			"name": "D%04d" % i, "production_order": "PO-%d" % i, "style_no": style, "customer": "", "stage": "织机",
			"work_group": "A", "work_process": "织片", "dispatch_time": "2026-12-01 08:00:00", "qty": 10,
			"received_qty": 0, "owed_qty": 10, "receive_status": "", "last_receipt_time": None, "shipment": "",
			"sign_status": "", "transferred_qty": 0, "source_dispatch": "", "from_group": "",
		}

	def test_style_is_filtered_in_the_database(self):
		self.api.get_board(filters={"style": "AB_1%", "status": "all"})
		kwargs = self.frappe.get_list.call_args.kwargs
		like = "%AB\\_1\\%%"
		self.assertEqual(kwargs["or_filters"], [["style_no", "like", like], ["production_order", "like", like]])
		self.assertEqual(kwargs["limit_page_length"], self.api.BOARD_LIMIT + 1)

	def test_no_style_no_or_filters_and_not_truncated(self):
		self.frappe.get_list.return_value = [_Row(self._row(1))]
		res = self.api.get_board(filters={"status": "all"})
		self.assertIsNone(self.frappe.get_list.call_args.kwargs["or_filters"])
		self.assertFalse(res["truncated"])

	def test_more_than_limit_is_flagged_and_cut(self):
		self.api.BOARD_LIMIT = 3
		self.frappe.get_list.return_value = [_Row(self._row(i)) for i in range(4)]
		res = self.api.get_board(filters={"status": "all"})
		self.assertTrue(res["truncated"])
		self.assertEqual(res["limit"], 3)
		shown = sum(g["count"] for a in res["areas"] for g in a["groups"])
		self.assertEqual(shown, 3)


class _Row(dict):
	__getattr__ = dict.get


if __name__ == "__main__":
	unittest.main()
