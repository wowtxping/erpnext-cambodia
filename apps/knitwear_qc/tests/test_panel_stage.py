import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "fixtures" / "customisations.json"
HOME_JS = ROOT / "apps" / "knitwear_qc" / "knitwear_qc" / "public" / "js" / "qc_inspector_home.js"


def data() -> dict:
	return json.loads(FIXTURES.read_text(encoding="utf-8"))


def client_script(name: str) -> str:
	return next(s["script"] for s in data()["Client Script"] if s["name"] == name)


def server_script(name: str) -> str:
	return next(s["script"] for s in data()["Server Script"] if s["name"] == name)


class PanelCheckingStageTests(unittest.TestCase):
	def test_stage_option_exists(self):
		cf = next(
			c
			for c in data()["Custom Field"]
			if c.get("dt") == "Quality Inspection" and c.get("fieldname") == "inspection_stage"
		)
		self.assertIn("查片报告 Panel Checking", (cf.get("options") or "").splitlines())

	def test_form_hides_aql_and_keeps_template_blank(self):
		src = client_script("Quality Inspection: autofill from PO")
		self.assertIn('var isPanel = stage === "查片报告 Panel Checking";', src)
		self.assertIn('frm.toggle_display("aql_section", !isPanel);', src)
		self.assertIn('"aql_sample_size"', src)
		self.assertIn('frm.doc.inspection_stage !== "查片报告 Panel Checking"', src)
		self.assertIn("blankTemplate", src)
		self.assertIn("qc-panel-stage", src)
		self.assertIn('stage: frm.doc.inspection_stage', src)

	def test_picker_uses_knitting_defects_and_skips_camera(self):
		src = client_script("Quality Inspection: defect by grade")
		self.assertIn('"查片报告 Panel Checking": "Knitting"', src)
		self.assertIn('!== "查片报告 Panel Checking" && newRow', src)
		self.assertIn('=== "查片报告 Panel Checking" ? "" : "Major"', src)

	def test_po_autofill_full_inspection_quantities(self):
		src = server_script("QC build from PO")
		self.assertIn('"查片报告 Panel Checking"):', src)
		self.assertIn('"sample_size": (po.get("qty") or 0) if stage == "查片报告 Panel Checking"', src)
		self.assertIn('"quality_inspection_template": "" if stage in ("缝盘 Linking", "查片报告 Panel Checking") else stage', src)
		self.assertIn('values["aql_sample_size"] = int(po.get("qty") or sample)', src)

	def test_home_card_opens_production_list_with_panel_type(self):
		# 卡片打开生产质检单列表并选好「查片报告」：质检单查片阶段 + QC Panel Inspection Report 一起显示
		src = HOME_JS.read_text(encoding="utf-8")
		panel = src.split('id: "panel"', 1)[1][:600]
		self.assertIn('route: ["qc-forms", "production"]', panel)
		self.assertIn('badge_key: "qi_stage_panel"', panel)
		self.assertIn('filters: { types: "panel" }', panel)

	def test_print_format_hides_aql_for_panel_checks(self):
		pf = next(p for p in data()["Print Format"] if p.get("name") == "QC 验货报告（毛衫）")
		html = pf["html"]
		self.assertIn('{% if doc.inspection_stage != "查片报告 Panel Checking" %}', html)
		self.assertIn('{% if doc.inspection_stage == "查片报告 Panel Checking" %}', html)
		self.assertIn("AQL 标准", html)


if __name__ == "__main__":
	unittest.main()
