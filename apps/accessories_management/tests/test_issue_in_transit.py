"""辅料出库单：出库即扣库存 -> 在途 -> 收货人签收 -> 已签收."""

from __future__ import annotations

import pathlib
import sys
import unittest
from unittest import mock

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
TESTS_DIR = pathlib.Path(__file__).resolve().parent
for p in (APP_ROOT, TESTS_DIR):
	if str(p) not in sys.path:
		sys.path.insert(0, str(p))

from test_accessories_security import _FakeDict, _make_fake_frappe, issue_mod  # noqa: E402

from accessories_management.domain import constants  # noqa: E402


class _Rec(_FakeDict):
	def __init__(self, **kw):
		super().__init__(flags=_FakeDict(), saved=0, **kw)

	def save(self, ignore_permissions=False):
		self["saved"] += 1
		self["current_stock_qty"] = int(self.received_qty) - int(self.issued_qty) + int(self.returned_qty)


class _Issue:
	"""Plain object: a dict subclass would shadow doc.items with dict.items."""

	def __init__(self, **kw):
		self.flags = _FakeDict()
		self.saved = 0
		self.__dict__.update(kw)

	def get(self, key, default=None):
		return getattr(self, key, default)

	def save(self):
		self.saved += 1

	def check_permission(self, _ptype):
		return True

	def as_dict(self):
		return dict(self.__dict__)


def _rec(name="ACC-1", stock=100):
	return _Rec(
		name=name,
		accessory_type="纽扣",
		is_stocked=1,
		qc_status="合格",
		is_closed=0,
		received_qty=stock,
		issued_qty=0,
		returned_qty=0,
		current_stock_qty=stock,
	)


class TestIssueInTransit(unittest.TestCase):
	def _frappe(self, issue, recs, roles):
		ff = _make_fake_frappe()
		ff.get_roles.return_value = roles
		ff.db.sql = mock.Mock()

		def get_doc(doctype, name):
			return issue if doctype == "Accessory Issue" else recs[name]

		ff.get_doc = mock.Mock(side_effect=get_doc)
		return ff

	def test_constants(self):
		self.assertEqual(constants.ISSUE_IN_TRANSIT, "在途")
		self.assertEqual(constants.ISSUE_WAIT_SIGN, "在途")
		self.assertEqual(constants.ISSUE_LEGACY_WAIT_SIGN, "待签收")

	def test_submit_deducts_stock_and_sets_in_transit(self):
		recs = {"ACC-1": _rec("ACC-1", 100), "ACC-2": _rec("ACC-2", 20)}
		issue = _Issue(
			name="AIS-1",
			issue_status="草稿",
			items=[_FakeDict(accessory_record="ACC-1", issue_qty=30), _FakeDict(accessory_record="ACC-2", issue_qty=20)],
		)
		ff = self._frappe(issue, recs, ["Accessories Supervisor"])
		with mock.patch.object(issue_mod, "frappe", ff), mock.patch.object(issue_mod, "can_supervise", return_value=True):
			issue_mod.submit_issue("AIS-1", "/files/sig.png", "张三")
		self.assertEqual(issue.issue_status, "在途")
		self.assertEqual(issue.stock_deducted, 1)
		self.assertEqual(recs["ACC-1"].issued_qty, 30)
		self.assertEqual(recs["ACC-1"].current_stock_qty, 70)
		self.assertEqual(recs["ACC-2"].current_stock_qty, 0)

		# Receiver signing does not deduct again
		with mock.patch.object(issue_mod, "frappe", ff), mock.patch.object(issue_mod, "can_workshop", return_value=True):
			issue_mod.sign_receive_issue("AIS-1", "/files/rcv.png", "李四")
		self.assertEqual(issue.issue_status, "已签收")
		self.assertEqual(issue.receiver_name, "李四")
		self.assertEqual(recs["ACC-1"].issued_qty, 30)
		self.assertEqual(recs["ACC-1"].saved, 1)

	def test_submit_short_stock_changes_nothing(self):
		recs = {"ACC-1": _rec("ACC-1", 100), "ACC-2": _rec("ACC-2", 5)}
		issue = _Issue(
			name="AIS-2",
			issue_status="草稿",
			items=[_FakeDict(accessory_record="ACC-1", issue_qty=30), _FakeDict(accessory_record="ACC-2", issue_qty=6)],
		)
		ff = self._frappe(issue, recs, [])
		with mock.patch.object(issue_mod, "frappe", ff), mock.patch.object(issue_mod, "can_supervise", return_value=True):
			with self.assertRaises(ff.ValidationError):
				issue_mod.submit_issue("AIS-2", "/files/sig.png")
		self.assertEqual(issue.issue_status, "草稿")
		self.assertEqual(recs["ACC-1"].issued_qty, 0)
		self.assertEqual(recs["ACC-1"].saved, 0)

	def test_sign_requires_in_transit(self):
		issue = _Issue(name="AIS-3", issue_status="草稿", items=[])
		ff = self._frappe(issue, {}, [])
		with mock.patch.object(issue_mod, "frappe", ff), mock.patch.object(issue_mod, "can_workshop", return_value=True):
			with self.assertRaises(ff.ValidationError):
				issue_mod.sign_receive_issue("AIS-3", "/files/rcv.png")

	def test_legacy_note_without_deduction_deducts_at_sign(self):
		recs = {"ACC-1": _rec("ACC-1", 50)}
		issue = _Issue(
			name="AIS-4",
			issue_status="在途",
			stock_deducted=0,
			items=[_FakeDict(accessory_record="ACC-1", issue_qty=10)],
		)
		ff = self._frappe(issue, recs, [])
		with mock.patch.object(issue_mod, "frappe", ff), mock.patch.object(issue_mod, "can_workshop", return_value=True):
			issue_mod.sign_receive_issue("AIS-4", "/files/rcv.png", "王五")
		self.assertEqual(issue.issue_status, "已签收")
		self.assertEqual(recs["ACC-1"].issued_qty, 10)


class TestStaticWiring(unittest.TestCase):
	def test_status_options_and_patch_registered(self):
		import json

		root = APP_ROOT / "accessories_management"
		meta = json.loads((root / "accessories_management/doctype/accessory_issue/accessory_issue.json").read_text("utf-8"))
		fields = {f["fieldname"]: f for f in meta["fields"]}
		self.assertEqual(fields["issue_status"]["options"].split("\n"), ["草稿", "在途", "已签收", "已取消"])
		self.assertEqual(fields["stock_deducted"]["fieldtype"], "Check")
		self.assertIn("accessories_management.patches.v1_0.issue_deduct_at_dispatch", (root / "patches.txt").read_text("utf-8"))
		js = (root / "accessories_management/doctype/accessory_issue/accessory_issue.js").read_text("utf-8")
		self.assertNotIn("待签收", js)


if __name__ == "__main__":
	unittest.main()
