import json
import pathlib
import re
import sys
import unittest

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))

from yarn_management.domain.constants import (  # noqa: E402
	HOME_CARDS,
	ROLE_PRODUCTION_MANAGER,
	ROLE_YARN_MERCHANDISER,
	ROLE_YARN_QC,
	ROLE_YARN_SUPERVISOR,
	ROLE_YARN_WORKSHOP,
	TOPUP_CANCELLED,
	TOPUP_DONE,
	TOPUP_DRAFT,
	TOPUP_WAIT_MANAGER,
	TOPUP_WAIT_RECEIVE,
)
from yarn_management.domain.topup import (  # noqa: E402
	can_cancel_status,
	can_topup_cancel,
	check_topup_stock,
	sum_by_stock_record,
	can_topup_step,
	is_topup_locked,
	next_topup_status,
	normalize_topup_lines,
	total_topup_weight,
)

PKG = APP_ROOT / "yarn_management"
DT = PKG / "yarn_management" / "doctype"
PARENT_JSON = DT / "yarn_top_up_request" / "yarn_top_up_request.json"
ITEM_JSON = DT / "yarn_top_up_request_item" / "yarn_top_up_request_item.json"
PARENT_PY = DT / "yarn_top_up_request" / "yarn_top_up_request.py"
PARENT_JS = DT / "yarn_top_up_request" / "yarn_top_up_request.js"


def line(rec="YR-1", lot="", kg=0, **extra):
	# lot = the picked 分缸 stock record ("" = none)
	d = {"yarn_record": rec, "source_issue_item": "row-" + rec, "composition_summary": "羊毛", "color_name": "黑", "topup_yarn_record": lot, "topup_dye_lot": ("DL-" + lot) if lot else "", "topup_weight_kg": kg}
	d.update(extra)
	return d


class TestTopupFlow(unittest.TestCase):
	def test_status_chain(self):
		self.assertEqual(next_topup_status("request", TOPUP_DRAFT), TOPUP_WAIT_MANAGER)
		self.assertEqual(next_topup_status("request", None), TOPUP_WAIT_MANAGER)
		self.assertEqual(next_topup_status("approve", TOPUP_WAIT_MANAGER), TOPUP_WAIT_RECEIVE)
		self.assertEqual(next_topup_status("receive", TOPUP_WAIT_RECEIVE), TOPUP_DONE)

	def test_steps_out_of_order_rejected(self):
		with self.assertRaises(ValueError):
			next_topup_status("approve", TOPUP_DRAFT)
		with self.assertRaises(ValueError):
			next_topup_status("receive", TOPUP_WAIT_MANAGER)
		with self.assertRaises(ValueError):
			next_topup_status("request", TOPUP_WAIT_MANAGER)
		with self.assertRaises(ValueError):
			next_topup_status("approve", TOPUP_CANCELLED)
		with self.assertRaises(ValueError):
			next_topup_status("bogus", TOPUP_DRAFT)

	def test_roles_per_step(self):
		self.assertTrue(can_topup_step("request", [ROLE_YARN_MERCHANDISER]))
		self.assertTrue(can_topup_step("request", [ROLE_YARN_SUPERVISOR]))
		self.assertFalse(can_topup_step("request", [ROLE_PRODUCTION_MANAGER]))
		self.assertFalse(can_topup_step("request", [ROLE_YARN_WORKSHOP]))

		self.assertTrue(can_topup_step("approve", [ROLE_PRODUCTION_MANAGER]))
		self.assertFalse(can_topup_step("approve", [ROLE_YARN_MERCHANDISER]))
		self.assertFalse(can_topup_step("approve", [ROLE_YARN_SUPERVISOR]))

		self.assertTrue(can_topup_step("receive", [ROLE_YARN_WORKSHOP]))
		self.assertTrue(can_topup_step("receive", [ROLE_YARN_SUPERVISOR]))
		self.assertFalse(can_topup_step("receive", [ROLE_YARN_MERCHANDISER]))
		self.assertFalse(can_topup_step("receive", [ROLE_YARN_QC]))

		for step in ("request", "approve", "receive"):
			self.assertTrue(can_topup_step(step, ["System Manager"]))

	def test_lock_and_cancel(self):
		self.assertFalse(is_topup_locked(TOPUP_DRAFT))
		self.assertFalse(is_topup_locked(None))
		for s in (TOPUP_WAIT_MANAGER, TOPUP_WAIT_RECEIVE, TOPUP_DONE, TOPUP_CANCELLED):
			self.assertTrue(is_topup_locked(s))
		self.assertEqual(TOPUP_WAIT_RECEIVE, "在途")
		self.assertTrue(can_cancel_status(TOPUP_DRAFT))
		self.assertTrue(can_cancel_status(TOPUP_WAIT_MANAGER))
		self.assertFalse(can_cancel_status(TOPUP_WAIT_RECEIVE))  # stock already deducted
		self.assertFalse(can_cancel_status(TOPUP_DONE))
		self.assertFalse(can_cancel_status(TOPUP_CANCELLED))
		self.assertTrue(can_topup_cancel([ROLE_PRODUCTION_MANAGER]))
		self.assertFalse(can_topup_cancel([ROLE_YARN_WORKSHOP]))


class TestTopupLines(unittest.TestCase):
	def test_blank_rows_dropped_and_values_cleaned(self):
		out = normalize_topup_lines([line("A", " L2 ", "3.456"), line("B"), line("C", "", 0)])
		self.assertEqual(len(out), 1)
		self.assertEqual(out[0]["topup_yarn_record"], "L2")
		self.assertEqual(out[0]["topup_weight_kg"], 3.46)

	def test_lot_and_weight_go_together(self):
		with self.assertRaisesRegex(ValueError, "分缸号"):
			normalize_topup_lines([line("A", "", 5)])
		with self.assertRaisesRegex(ValueError, "补纱重量"):
			normalize_topup_lines([line("A", "L1", 0)])

	def test_nothing_filled(self):
		with self.assertRaisesRegex(ValueError, "至少"):
			normalize_topup_lines([line("A"), line("B")])
		with self.assertRaises(ValueError):
			normalize_topup_lines([])

	def test_negative_and_bad_weight(self):
		with self.assertRaises(ValueError):
			normalize_topup_lines([line("A", "L1", -1)])
		with self.assertRaises(ValueError):
			normalize_topup_lines([line("A", "L1", "abc")])

	def test_same_yarn_multiple_lots_allowed_but_not_duplicate(self):
		out = normalize_topup_lines([line("A", "L1", 2), line("A", "L2", 3)])
		self.assertEqual(len(out), 2)
		self.assertEqual(total_topup_weight(out), 5.0)
		with self.assertRaisesRegex(ValueError, "重复"):
			normalize_topup_lines([line("A", "L1", 2), line("A", "L1", 3)])
		# same lot on different yarns is fine
		self.assertEqual(len(normalize_topup_lines([line("A", "L1", 2), line("B", "L1", 3)])), 2)

	def test_stock_check_sums_per_record(self):
		lines = [line("A", "L1", 2), line("B", "L1", 3), line("A", "L2", 4)]
		self.assertEqual(sum_by_stock_record(lines), {"L1": 5.0, "L2": 4.0})
		self.assertEqual(check_topup_stock(lines, {"L1": 5, "L2": 10}), {"L1": 5.0, "L2": 4.0})
		with self.assertRaisesRegex(ValueError, "库存只有 4.99"):
			check_topup_stock(lines, {"L1": 4.99, "L2": 10}, {"L1": "DL-L1"})
		with self.assertRaises(ValueError):
			check_topup_stock(lines, {"L2": 10})


class TestTopupSchema(unittest.TestCase):
	def test_doctype_json(self):
		parent = json.loads(PARENT_JSON.read_text(encoding="utf-8"))
		item = json.loads(ITEM_JSON.read_text(encoding="utf-8"))
		self.assertEqual(parent["name"], "Yarn Top-up Request")
		self.assertEqual(item["name"], "Yarn Top-up Request Item")
		self.assertEqual(item["istable"], 1)
		fields = {f["fieldname"]: f for f in parent["fields"]}
		self.assertEqual(fields["yarn_issue"]["options"], "Yarn Issue")
		self.assertEqual(fields["yarn_issue"]["reqd"], 1)
		self.assertEqual(fields["items"]["options"], "Yarn Top-up Request Item")
		statuses = fields["topup_status"]["options"].split("\n")
		self.assertEqual(statuses, [TOPUP_DRAFT, TOPUP_WAIT_MANAGER, TOPUP_WAIT_RECEIVE, TOPUP_DONE, TOPUP_CANCELLED])
		for prefix in ("requester", "manager", "receiver"):
			for suffix in ("signature", "signed_by", "name", "signed_on"):
				self.assertEqual(fields[f"{prefix}_{suffix}"].get("read_only"), 1, f"{prefix}_{suffix}")
		self.assertEqual(parent["field_order"], [f["fieldname"] for f in parent["fields"]])
		item_fields = {f["fieldname"] for f in item["fields"]}
		self.assertTrue({"topup_yarn_record", "topup_dye_lot", "topup_weight_kg", "source_issue_item", "yarn_record", "dye_lot"} <= item_fields)

		roles = {p["role"]: p for p in parent["permissions"]}
		self.assertEqual(roles[ROLE_YARN_MERCHANDISER].get("create"), 1)
		self.assertEqual(roles[ROLE_PRODUCTION_MANAGER].get("write"), 1)
		self.assertFalse(roles[ROLE_PRODUCTION_MANAGER].get("create"))
		self.assertEqual(roles[ROLE_YARN_WORKSHOP].get("write"), 1)

	def test_issue_readable_by_new_roles(self):
		issue = json.loads((DT / "yarn_issue" / "yarn_issue.json").read_text(encoding="utf-8"))
		roles = {p["role"] for p in issue["permissions"]}
		self.assertIn(ROLE_YARN_MERCHANDISER, roles)
		self.assertIn(ROLE_PRODUCTION_MANAGER, roles)

	def test_controller_and_js_wired(self):
		py = PARENT_PY.read_text(encoding="utf-8")
		js = PARENT_JS.read_text(encoding="utf-8")
		self.assertIn("class YarnTopupRequest(Document)", py)
		for fn in ("get_issue_lines", "get_topup_lots", "sign_topup_request", "cancel_topup_request"):
			self.assertRegex(py, r"@frappe\.whitelist\(\)\ndef " + fn)
			self.assertIn(fn, js)
		self.assertIn("allow_topup_transition", py)
		# 生产经理签字 = 补纱发出 → deduct stock
		self.assertIn('if step == "approve":\n\t\t_deduct_stock(doc)', py)
		self.assertIn("rec.issued_weight_kg = round(", py)
		self.assertIn("allow_system_sync", py)
		self.assertIn("openSignaturePad", js)
		# JS step roles mirror the server rules
		for role in (ROLE_YARN_MERCHANDISER, ROLE_PRODUCTION_MANAGER, ROLE_YARN_WORKSHOP):
			self.assertIn(f'"{role}"', js)

	def test_home_card(self):
		card = next(c for c in HOME_CARDS if c["id"] == "topup")
		self.assertEqual(card["zh"], "补纱申请")
		self.assertEqual(card["route"], ["List", "Yarn Top-up Request"])
		home = (PKG / "public" / "js" / "yarn_home.js").read_text(encoding="utf-8")
		self.assertIn('"Yarn Top-up Request"', home)
		self.assertIn('"plus-circle"', home)
		api = (PKG / "api.py").read_text(encoding="utf-8")
		self.assertIn("pending_topup_count", api)
		self.assertTrue(re.search(r'"Yarn Top-up Request", "label": "补纱申请"', (PKG / "install.py").read_text(encoding="utf-8")))


if __name__ == "__main__":
	unittest.main()
