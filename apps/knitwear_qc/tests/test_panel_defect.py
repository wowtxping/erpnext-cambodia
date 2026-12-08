import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "fixtures" / "customisations.json"
SCRIPT = ROOT / "apps" / "knitwear_qc" / "knitwear_qc" / "public" / "js" / "qc_report_defects.js"
HOOKS = ROOT / "apps" / "knitwear_qc" / "knitwear_qc" / "hooks.py"


def _fixtures() -> dict:
	return json.loads(FIXTURES.read_text(encoding="utf-8"))


class PanelDefectPickerTests(unittest.TestCase):
	def test_panel_has_defect_table_after_defect_qty(self):
		panel = next(d for d in _fixtures()["DocType"] if d["name"] == "QC Panel Inspection Report")
		names = [f["fieldname"] for f in panel["fields"]]
		self.assertIn("defect_section", names)
		self.assertIn("defect_log", names)
		self.assertLess(names.index("defect_qty"), names.index("defect_log"))
		self.assertLess(names.index("defect_log"), names.index("checklist_section"))
		log = next(f for f in panel["fields"] if f["fieldname"] == "defect_log")
		self.assertEqual(log["fieldtype"], "Table")
		self.assertEqual(log["options"], "QC Panel Defect")

	def test_child_table_is_three_language_and_has_no_photo(self):
		child = next(d for d in _fixtures()["DocType"] if d["name"] == "QC Panel Defect")
		self.assertEqual(child["istable"], 1)
		fields = [f["fieldname"] for f in child["fields"]]
		for name in ("defect", "category", "garment_no", "qty", "defect_qty", "location", "is_child", "remark"):
			self.assertIn(name, fields)
		self.assertNotIn("photo", fields)
		self.assertNotIn("take_photo", fields)

	def test_script_has_two_buttons_and_panel_defaults_to_knitting(self):
		src = SCRIPT.read_text(encoding="utf-8")
		for token in (
			"添加疵品",
			"Add Garment",
			"添加疵点",
			"Add Defect",
			'"QC Panel Inspection Report": "Knitting"',
			"defect_name_zh",
			"defect_name_en",
			"defect_name_kh",
		):
			self.assertIn(token, src)
		self.assertNotIn("qc_camera", src)

	def test_script_groups_child_rows_under_a_garment(self):
		src = SCRIPT.read_text(encoding="utf-8")
		self.assertIn("max_garment_no", src)
		self.assertIn("is_child: child", src)
		self.assertIn("garment_no: child ? last : last + 1", src)

	def test_qc_chapian_can_read_defect_master(self):
		perms = [
			p
			for p in _fixtures().get("Custom DocPerm", [])
			if p.get("parent") == "QC Defect" and p.get("role") == "QC查片"
		]
		self.assertEqual(len(perms), 1)
		self.assertEqual(perms[0].get("read"), 1)

	def test_hooks_serves_versioned_asset(self):
		hooks_src = HOOKS.read_text(encoding="utf-8")
		self.assertIn("/assets/knitwear_qc/js/qc_report_defects.js?v=2", hooks_src)
		self.assertNotIn("qc_panel_defect.js", hooks_src)


if __name__ == "__main__":
	unittest.main()
