"""Regression tests for knitwear_qc, fixtures, scripts, and site fixes."""

from __future__ import annotations

import json
import pathlib
import sys
import types
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[3]
QC_APP = ROOT / "apps" / "knitwear_qc"
if str(QC_APP) not in sys.path:
	sys.path.insert(0, str(QC_APP))

FIXTURES = ROOT / "fixtures" / "customisations.json"


class QcAuditFixTests(unittest.TestCase):
	def test_cleanup_legacy_garment_no_backfill_requires_multi_row_non_child(self):
		fake_frappe = types.ModuleType("frappe")
		captured_sql = []
		fake_frappe.db = types.SimpleNamespace(
			has_column=lambda dt, col: dt == "QC Defect Log" and col in ("garment_no", "is_child"),
			sql=lambda q, *a, **kw: captured_sql.append(q),
		)
		with mock.patch.dict(sys.modules, {"frappe": fake_frappe}):
			from knitwear_qc import install as install_mod

			install_mod.cleanup_legacy_garment_no_backfill()

		self.assertEqual(len(captured_sql), 1)
		self.assertIn("COUNT(*) > 1", captured_sql[0])
		self.assertIn("SUM(IFNULL(d.is_child, 0)) = 0", captured_sql[0])

	def test_realtime_notify_update_handles_cancel_and_resets_qi_signed(self):
		calls = []
		fake_frappe = types.ModuleType("frappe")
		fake_frappe.db = types.SimpleNamespace(
			exists=lambda dt, name=None: dt == "DocType" and name == "QC Inspection Task",
			set_value=lambda dt, name, vals: calls.append((dt, name, vals)),
			after_commit=types.SimpleNamespace(add=lambda fn: None),
		)
		fake_frappe.get_all = lambda dt, filters=None, pluck=None: ["TASK-1"]
		with mock.patch.dict(sys.modules, {"frappe": fake_frappe}):
			from knitwear_qc import realtime as rt_mod

			rt_mod.notify_update({"doctype": "Quality Inspection", "name": "QI-1"}, method="on_cancel")
		self.assertEqual(
			calls,
			[("QC Inspection Task", "TASK-1", {"quality_inspection": None, "status": "待接单 Open", "qi_signed": 0})],
		)

	def test_fixture_scripts_and_indexes_updated(self):
		data = json.loads(FIXTURES.read_text(encoding="utf-8"))
		cs = {c["name"]: c["script"] for c in data["Client Script"]}
		ss = {s["name"]: s["script"] for s in data["Server Script"]}

		self.assertNotIn("r.item_no", cs["Knitwear QI sample size"])
		self.assertIn("r.garment_no", cs["Knitwear QI sample size"])
		self.assertIn("r.message.qc_task", cs["QC Inspection Task: form"])
		self.assertIn("qcPreviousOnload", cs["Quality Inspection: list colours"])
		self.assertIn('task.status == "已取消 Cancelled"', ss["QC task start inspection"])
		self.assertIn('frappe.db.set_value("QC Inspection Task", t, "qi_signed", 1', ss["QC supervisor sign"])
		self.assertIn("Quality Manager", ss["QC task dispatch"])
		self.assertIn("PermissionError", ss["QC task dispatch"])
		self.assertIn('doc.inspection_stage == "查片报告 Panel Checking"', ss["Knitwear QC verdict"])

		cfs = {c["name"]: c for c in data["Custom Field"] if c.get("dt") == "Quality Inspection"}
		for fn in ("customer_style", "inspection_stage", "production_order", "qc_inspector", "workshop"):
			self.assertEqual(cfs[f"Quality Inspection-{fn}"].get("search_index"), 1)

	def test_import_script_sorts_child_doctypes_and_defaults_localhost(self):
		src = (ROOT / "scripts" / "import_customisations.py").read_text(encoding="utf-8")
		self.assertIn('os.environ.get("FRAPPE_SITE", "localhost")', src)
		self.assertIn('frappe.db.savepoint("import_row")', src)
		self.assertIn('rows.sort(key=lambda r: 0 if int(r.get("istable") or 0) else 1)', src)
		self.assertIn("sys.exit(1)", src)


if __name__ == "__main__":
	unittest.main()
