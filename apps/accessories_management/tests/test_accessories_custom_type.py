from __future__ import annotations

import pathlib
import sys
import types
import unittest
from unittest import mock

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))


def _fake_modules():
	fake_frappe = types.ModuleType("frappe")
	fake_frappe._ = lambda msg: msg
	fake_frappe.whitelist = lambda *a, **k: (lambda fn: fn)
	fake_frappe.PermissionError = type("PermissionError", (Exception,), {})
	fake_frappe.ValidationError = type("ValidationError", (Exception,), {})

	def _throw(msg, exc=None):
		raise (exc or fake_frappe.ValidationError)(msg)

	fake_frappe.throw = _throw
	fake_frappe.db = mock.Mock()
	fake_frappe.has_permission = mock.Mock(return_value=True)
	fake_frappe.get_doc = mock.Mock()
	model = types.ModuleType("frappe.model")
	document = types.ModuleType("frappe.model.document")
	document.Document = type("Document", (), {})
	utils_mod = types.ModuleType("accessories_management.accessories_management.utils")
	utils_mod.fetch_po_snapshot = lambda po: {}
	return fake_frappe, {
		"frappe": fake_frappe,
		"frappe.model": model,
		"frappe.model.document": document,
		"accessories_management.accessories_management.utils": utils_mod,
	}


class TestCustomAccessoryType(unittest.TestCase):
	def _load(self):
		fake_frappe, modules = _fake_modules()
		patcher = mock.patch.dict(sys.modules, modules)
		patcher.start()
		self.addCleanup(patcher.stop)
		sys.modules.pop("accessories_management.accessories_management.doctype.accessory_receipt.accessory_receipt", None)
		from accessories_management.accessories_management.doctype.accessory_receipt import accessory_receipt as mod

		self.addCleanup(
			sys.modules.pop, "accessories_management.accessories_management.doctype.accessory_receipt.accessory_receipt", None
		)
		return fake_frappe, mod

	def test_clean_name(self):
		_, mod = self._load()
		self.assertEqual(mod.clean_custom_type_name("  魔术  贴 "), "魔术 贴")
		self.assertEqual(mod.clean_custom_type_name(None), "")

	def test_creates_new_type_under_hardware_category(self):
		fake_frappe, mod = self._load()
		fake_frappe.db.get_value.return_value = None
		inserted = mock.Mock()
		inserted.get = lambda f: {"type_name": "魔术贴", "category": "五金与辅料"}.get(f)
		fake_frappe.get_doc.return_value.insert.return_value = inserted

		res = mod.create_custom_accessory_type(" 魔术贴 ")

		payload = fake_frappe.get_doc.call_args.args[0]
		self.assertEqual(payload["type_name"], "魔术贴")
		self.assertEqual(payload["category"], "五金与辅料")
		self.assertEqual(payload["type_code"], "TRM-CUSTOM")
		self.assertEqual(payload["is_active"], 1)
		self.assertEqual(res["type_name"], "魔术贴")
		fake_frappe.has_permission.assert_called_with("Accessory Receipt", "create", throw=True)

	def test_reuses_existing_and_reactivates(self):
		fake_frappe, mod = self._load()
		fake_frappe.db.get_value.return_value = {"type_name": "铁牌", "is_active": 0}
		res = mod.create_custom_accessory_type("铁牌")
		fake_frappe.get_doc.assert_not_called()
		fake_frappe.db.set_value.assert_called_once_with("Accessory Type", "铁牌", "is_active", 1)
		self.assertEqual(res["is_active"], 1)

	def test_rejects_blank_and_generic_names(self):
		fake_frappe, mod = self._load()
		for bad in ("", "   ", "其它", "其他"):
			with self.assertRaises(fake_frappe.ValidationError):
				mod.create_custom_accessory_type(bad)


class TestSharedRecordsForStyle(unittest.TestCase):
	_load = TestCustomAccessoryType._load

	def test_lists_shared_records_from_other_receipts_only(self):
		fake_frappe, mod = self._load()
		fake_frappe.get_all = mock.Mock(
			return_value=[
				{"name": "AR-1", "accessory_type": "吊牌", "source_receipt": "REC-A"},
				{"name": "AR-2", "accessory_type": "纽扣", "source_receipt": "REC-B"},
			]
		)
		rows = mod.get_shared_records_for_po("PO-B", "REC-B")
		self.assertEqual([r["name"] for r in rows], ["AR-1"])
		filters = fake_frappe.get_all.call_args.kwargs["filters"]
		self.assertEqual(filters, {"production_order": "PO-B", "is_shared": 1, "is_closed": 0})
		self.assertEqual(len(mod.get_shared_records_for_po("PO-B", None)), 2)


if __name__ == "__main__":
	unittest.main()
