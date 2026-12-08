import ast
import json
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[3]


def _load_customisations() -> dict:
    return json.loads((ROOT / "fixtures" / "customisations.json").read_text(encoding="utf-8"))


class KnittingFieldsAndStageTemplatesTests(unittest.TestCase):
    def test_knitting_progress_and_expected_completion_date_fields(self):
        data = _load_customisations()
        cfs = {c["name"]: c for c in data.get("Custom Field", []) if c.get("dt") == "Quality Inspection"}

        kp = cfs.get("Quality Inspection-knitting_progress")
        self.assertIsNotNone(kp)
        self.assertEqual(kp["fieldtype"], "Data")
        self.assertEqual(kp["depends_on"], "eval:doc.inspection_stage=='织机 Knitting'")

        ecd = cfs.get("Quality Inspection-expected_completion_date")
        self.assertIsNotNone(ecd)
        self.assertEqual(ecd["fieldtype"], "Date")
        self.assertEqual(ecd["depends_on"], "eval:doc.inspection_stage=='织机 Knitting'")

        self.assertEqual(
            cfs["Quality Inspection-cartons"]["depends_on"],
            "eval:doc.inspection_stage=='预尾期 Prefinal' || doc.inspection_stage=='尾期 Final'",
        )
        self.assertEqual(cfs["Quality Inspection-progress_pct"]["hidden"], 1)
        self.assertEqual(cfs["Quality Inspection-progress_pct"]["print_hide"], 1)
        self.assertEqual(cfs["Quality Inspection-lot_no"]["hidden"], 1)
        self.assertEqual(cfs["Quality Inspection-lot_no"]["print_hide"], 1)

        # Ensure report_section fields are placed before pp_section so they are not hidden by Pre-Production Meeting depends_on
        self.assertEqual(cfs["Quality Inspection-production_order"]["insert_after"], "report_section")
        self.assertEqual(cfs["Quality Inspection-lot_no"]["insert_after"], "production_order")
        self.assertEqual(cfs["Quality Inspection-pp_section"]["insert_after"], "qc_inspector")

    def test_description_hidden_template_dropdown_and_readings_status_first(self):
        data = _load_customisations()
        pss = {p["name"]: p for p in data.get("Property Setter", [])}

        self.assertEqual(pss["Quality Inspection-description-hidden"]["value"], "1")
        self.assertEqual(pss["Quality Inspection-naming_series-options"]["value"], "QA.YYYY.-\nMAT-QA-.YYYY.-")
        self.assertEqual(pss["Quality Inspection-naming_series-default"]["value"], "QA.YYYY.-")
        self.assertEqual(pss["Quality Inspection Reading-manual_inspection-default"]["value"], "1")

        order = json.loads(pss["Quality Inspection Reading-main-field_order"]["value"])
        self.assertEqual(order[0], "status")
        self.assertLess(order.index("status"), order.index("specification"))

        cs_by_name = {c["name"]: c["script"] for c in data.get("Client Script", [])}
        autofill = cs_by_name["Quality Inspection: autofill from PO"]
        for expected in (
            "qc-tpl-select",
            "qc_render_template_dropdown",
            "qc_sync_knitting_fields",
            "qc_enforce_manual_readings",
            'frm.toggle_display("description", false)',
            'frm.toggle_display("progress_pct", false)',
            'frm.toggle_display("lot_no", false)',
            'frm.toggle_display(["weight_req", "weight_act"], showWeights)',
            'frm.toggle_display("cartons", showCartons)',
            'frm.toggle_display(["knitting_progress", "expected_completion_date"]',
            ".col[data-fieldname='status']",
            "order: 2 !important",
            "order: 3 !important",
        ):
            self.assertIn(expected, autofill)

    def test_checklist_removed_from_ui_scripts_and_empty_printout(self):
        data = _load_customisations()
        cfs = {c["name"]: c for c in data.get("Custom Field", []) if c.get("dt") == "Quality Inspection"}
        for name in ("Quality Inspection-checklist_section", "Quality Inspection-checklist"):
            self.assertEqual(cfs[name].get("hidden"), 1, name)
            self.assertEqual(cfs[name].get("print_hide"), 1, name)
        self.assertEqual(cfs["Quality Inspection-defect_log"]["insert_after"], "defect_section")
        self.assertEqual(cfs["Quality Inspection-aql_section"]["fieldtype"], "Section Break")
        self.assertEqual(cfs["Quality Inspection-aql_section"].get("hidden"), 1)
        self.assertEqual(cfs["Quality Inspection-aql_section"]["insert_after"], "minor_count")
        self.assertEqual(cfs["Quality Inspection-aql_major"]["insert_after"], "aql_section")
        for fn in ("Quality Inspection-weight_req", "Quality Inspection-weight_act"):
            self.assertIn("缝盘 Linking", cfs[fn].get("depends_on") or "")
        for fn in (
            "Quality Inspection-record_type",
            "Quality Inspection-inspection_level",
            "Quality Inspection-qc_signature",
            "Quality Inspection-supervisor_signature",
        ):
            self.assertEqual(cfs[fn].get("hidden"), 1, fn)
        # 检验数 is visible again; both numbers sit under the appearance-defect section
        self.assertEqual(cfs["Quality Inspection-lot_qty"].get("hidden"), 0)
        ps_by_name = {p["name"]: p for p in data.get("Property Setter", [])}
        for ps_name in (
            "Quality Inspection-report_date-hidden",
            "Quality Inspection-status-hidden",
            "Quality Inspection-verified_by-hidden",
        ):
            self.assertEqual(ps_by_name[ps_name]["value"], "1", ps_name)
        self.assertEqual(
            ps_by_name["Quality Inspection-sample_size-label"]["value"],
            "抽查样本数 Sample Checked",
        )
        self.assertEqual(cfs["Quality Inspection-aql_sample_size"].get("hidden"), 0)
        self.assertEqual(cfs["Quality Inspection-aql_sample_size"].get("read_only"), 1)
        field_order = json.loads(ps_by_name["Quality Inspection-main-field_order"]["value"])
        defect_at = field_order.index("defect_section")
        self.assertEqual(
            field_order[defect_at + 1:defect_at + 4],
            ["lot_qty", "aql_sample_size", "sample_size"],
        )
        self.assertLess(field_order.index("sample_size"), field_order.index("defect_log"))
        self.assertEqual(cfs["Quality Inspection-size_chart_section"]["insert_after"], "qc_verdict")
        self.assertEqual(cfs["Quality Inspection-checklist_section"]["insert_after"], "upload_size_chart")

        cs_by_name = {c["name"]: c["script"] for c in data.get("Client Script", [])}
        self.assertNotIn("qc_fill_checklist", cs_by_name["Quality Inspection: autofill from PO"])
        self.assertNotIn('"checklist"', cs_by_name["Quality Inspection: pre-production meeting"])
        self.assertNotIn('"checklist_section"', cs_by_name["Quality Inspection: pre-production meeting"])

        ss_by_name = {s["name"]: s["script"] for s in data.get("Server Script", [])}
        for ss_name in ("QC build from PO", "QC task start inspection"):
            self.assertNotIn("checklist", ss_by_name[ss_name], ss_name)
            self.assertIn('"quality_inspection_template": "" if stage in ("缝盘 Linking", "查片报告 Panel Checking") else stage', ss_by_name[ss_name], ss_name)
            self.assertIn('"naming_series": "QA.YYYY.-"', ss_by_name[ss_name], ss_name)
            self.assertIn("get_item_specification_details", ss_by_name[ss_name], ss_name)
            self.assertIn("manual_inspection = 1", ss_by_name[ss_name], ss_name)

        self.assertIn("r.manual_inspection = 1", ss_by_name["Knitwear QC verdict"])

        pf = next(p for p in data.get("Print Format", []) if p.get("name") == "QC 验货报告（毛衫）")
        self.assertIn("{% if doc.checklist %}", pf["html"])
        self.assertIn("doc.knitting_progress", pf["html"])
        self.assertIn("doc.expected_completion_date", pf["html"])

    def test_stage_checklist_templates_saved_in_knitwear_qc_install(self):
        install_py = (ROOT / "apps" / "knitwear_qc" / "knitwear_qc" / "install.py").read_text(encoding="utf-8")
        tree = ast.parse(install_py)
        self.assertIn("ensure_stage_inspection_templates", install_py)
        common = None
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                if node.targets[0].id == "COMMON_STAGE_CHECKS":
                    common = ast.literal_eval(node.value)
        self.assertEqual(len(common), 11)
        for stage in (
            "织机 Knitting",
            "缝盘 Linking",
            "中期 In-line",
            "首件 Initial",
            "后整 Finishing",
            "预尾期 Prefinal",
            "尾期 Final",
        ):
            self.assertIn(f'"{stage}"', install_py)

    def test_start_qc_stage_dialog_uses_two_column_grid(self):
        data = _load_customisations()
        cs_by_name = {c["name"]: c["script"] for c in data.get("Client Script", [])}
        for name in ("Production Order: start QC", "Production Order: start QC from list"):
            s = cs_by_name[name]
            self.assertIn("qc-stage-grid", s, name)
            self.assertIn("display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px", s, name)
            self.assertIn("width:100%;min-width:0;", s, name)
            self.assertNotIn("min-width:190px", s, name)

        qc_start = (ROOT / "site" / "qc_start.js").read_text(encoding="utf-8")
        self.assertIn("qc-stage-grid", qc_start)
        self.assertIn("display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px", qc_start)
        self.assertIn("width:100%;min-width:0;", qc_start)
        self.assertNotIn("min-width:180px", qc_start)

    def test_start_qc_from_list_shows_paginated_draft_cards_above_search(self):
        data = _load_customisations()
        cs_by_name = {c["name"]: c["script"] for c in data.get("Client Script", [])}
        s = cs_by_name["Production Order: start QC from list"]
        self.assertIn("qc-draft-card", s)
        self.assertIn("qc-draft-pager", s)
        self.assertIn("limit_page_length: 6", s)
        self.assertIn("rows.slice(0, 5)", s)
        self.assertLess(s.index('fieldname: "drafts"'), s.index('fieldname: "po"'))

        qc_start = (ROOT / "site" / "qc_start.js").read_text(encoding="utf-8")
        self.assertIn("qc-draft-card", qc_start)
        self.assertIn("qc-draft-pager", qc_start)
        self.assertIn("limit_page_length: 6", qc_start)
        self.assertIn("rows.slice(0, 5)", qc_start)
        self.assertLess(qc_start.index("qc-drafts-wrap"), qc_start.index("qc-po-search"))

    def test_qc_inspector_can_delete_own_quality_inspection_drafts(self):
        data = _load_customisations()
        qi_qci_perms = [
            p for p in data.get("Custom DocPerm", [])
            if p.get("parent") == "Quality Inspection" and p.get("role") == "QC Inspector"
        ]
        by_owner_flag = {p.get("if_owner"): p for p in qi_qci_perms}
        self.assertIn(0, by_owner_flag)
        self.assertIn(1, by_owner_flag)
        self.assertEqual(by_owner_flag[0].get("create"), 1)
        self.assertEqual(by_owner_flag[0].get("delete"), 0)
        self.assertEqual(by_owner_flag[1].get("delete"), 1)
        self.assertEqual(by_owner_flag[1].get("read"), 1)
        self.assertEqual(by_owner_flag[1].get("write"), 1)

        install_py = (ROOT / "apps" / "knitwear_qc" / "knitwear_qc" / "install.py").read_text(encoding="utf-8")
        self.assertIn("def ensure_quality_inspection_permissions", install_py)

    def test_qi_replaces_factory_with_piece_rate_work_group_picker(self):
        data = _load_customisations()
        cfs = {c.get("name"): c for c in data.get("Custom Field", []) if c.get("dt") == "Quality Inspection"}
        self.assertEqual(cfs["Quality Inspection-workshop"]["label"], "组别 Group")
        self.assertIsNone(cfs["Quality Inspection-workshop"].get("depends_on"))

        cs_by_name = {c["name"]: c["script"] for c in data.get("Client Script", [])}
        autofill_js = cs_by_name["Quality Inspection: autofill from PO"]
        self.assertIn("QC_WORK_GROUP_ROWS", autofill_js)
        self.assertIn("选择组别", autofill_js)

        ss_by_name = {s["name"]: s["script"] for s in data.get("Server Script", [])}
        self.assertIn('"workshop": "",', ss_by_name["QC build from PO"])
        self.assertNotIn("po.get(\"factory\")", ss_by_name["Knitwear QC verdict"])
