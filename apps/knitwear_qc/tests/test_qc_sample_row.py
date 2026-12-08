"""质检单数量行：检验数 + AQL样本数（自动/只读）+ 抽查样本数（留空/手填）。"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
import unittest

try:
    import jinja2
except ImportError:  # pragma: no cover
    jinja2 = None

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "fixtures" / "customisations.json"


class QcSampleRowTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(FIXTURES.read_text(encoding="utf-8"))
        self.custom_fields = {
            f["name"]: f for f in self.data["Custom Field"] if f.get("dt") == "Quality Inspection"
        }
        self.setters = {p["name"]: p for p in self.data["Property Setter"]}
        self.client_scripts = {c["name"]: c["script"] for c in self.data["Client Script"]}
        self.server_scripts = {s["name"]: s["script"] for s in self.data["Server Script"]}

    def test_two_numbers_on_one_row_and_checked_sample_below(self):
        lot = self.custom_fields["Quality Inspection-lot_qty"]
        self.assertEqual(lot["hidden"], 0)
        self.assertEqual(lot["label"], "检验数 Inspection Qty")

        aql = self.custom_fields["Quality Inspection-aql_sample_size"]
        self.assertEqual(aql["fieldtype"], "Int")
        self.assertEqual(aql["label"], "AQL样本数 AQL Sample Size")
        self.assertEqual(aql["read_only"], 1)
        self.assertEqual(aql["hidden"], 0)
        self.assertEqual(aql["insert_after"], "lot_qty")

        self.assertEqual(
            self.setters["Quality Inspection-sample_size-label"]["value"],
            "抽查样本数 Sample Checked",
        )
        self.assertEqual(self.setters["Quality Inspection-sample_size-default"]["value"], "")
        self.assertEqual(self.setters["Quality Inspection-sample_size-reqd"]["value"], "0")

        order = json.loads(self.setters["Quality Inspection-main-field_order"]["value"])
        defect_at = order.index("defect_section")
        self.assertEqual(
            order[defect_at + 1:defect_at + 5],
            ["lot_qty", "aql_sample_size", "sample_size", "workshop"],
        )
        self.assertEqual(order[defect_at + 5], "defect_log")
        self.assertEqual(self.custom_fields["Quality Inspection-workshop"]["insert_after"], "sample_size")

    def test_client_script_auto_calculates_aql_and_defaults_checked_sample_by_stage(self):
        script = self.client_scripts["Knitwear QI sample size"]
        for token in (
            'aql_sample_size: function (frm) { qc_set_accept(frm); }',
            "function qc_refresh_aql_sample(frm)",
            "function qc_backfill_aql_sample(frm)",
            "function qc_default_lot_qty(frm)",
            "function qc_sync_lot_from_ship(frm)",
            "function qc_default_checked_sample(frm, stage_changed)",
            'QC_SAMPLE_32_STAGES = ["中期 In-line", "预尾期 Prefinal", "尾期 Final"]',
            "return QC_SAMPLE_32_STAGES.indexOf(stage) >= 0 ? 32 : 24",
            'frm.set_value("sample_size", def)',
            'frm.set_value("aql_sample_size", n)',
            "frm.doc.aql_sample_size = n",
            "qc-sample-row-css",
            "grid-template-columns: minmax(0, 1fr) minmax(0, 1fr)",
            "grid-column: 1 / -1",
            "@media (max-width: 767px)",
        ):
            self.assertIn(token, script, token)
        # the checked sample must never be auto-filled from the AQL sample
        self.assertNotIn('frm.set_value("sample_size", n)', script)
        self.assertNotIn("qc_sample_size_changed", script)

    def test_server_script_keeps_the_checked_sample(self):
        script = self.server_scripts["Knitwear QC verdict"]
        self.assertIn("if lot:\n    doc.aql_sample_size = SIZES[idx]", script)
        self.assertNotIn("doc.sample_size = SIZES[idx]", script)
        self.assertIn("n = int(doc.sample_size or doc.aql_sample_size or 0)", script)
        self.assertIn(
            'doc.sample_size = 32 if doc.inspection_stage in ("中期 In-line", "预尾期 Prefinal", "尾期 Final") else 24',
            script,
        )
        build = self.server_scripts["QC build from PO"]
        self.assertIn(
            'values["aql_sample_size"] = int(po.get("qty") or sample) if stage == "查片报告 Panel Checking" else int(sample)',
            build,
        )
        self.assertIn(
            '"sample_size": (po.get("qty") or 0) if stage == "查片报告 Panel Checking" else (32 if stage in ("中期 In-line", "预尾期 Prefinal", "尾期 Final") else 24)',
            build,
        )

    def test_group_is_required_only_on_submit(self):
        workshop = self.custom_fields["Quality Inspection-workshop"]
        self.assertEqual(workshop["label"], "组别 Group")
        self.assertEqual(workshop.get("reqd"), 0)  # drafts can still be saved

        ss = next(s for s in self.data["Server Script"] if s["name"] == "QC require group")
        self.assertEqual(ss["doctype_event"], "Before Submit")
        self.assertEqual(ss["reference_doctype"], "Quality Inspection")
        self.assertEqual(ss["script_type"], "DocType Event")
        self.assertIn('frappe.throw("请选择组别 Please select group")', ss["script"])
        self.assertIn('doc.get("workshop")', ss["script"])

        cs = self.client_scripts["Quality Inspection: autofill from PO"]
        self.assertIn('field.$wrapper.find(".control-label").addClass("reqd")', cs)
        self.assertIn("qc_bind_work_group_picker", cs)
        self.assertGreater(len(cs.splitlines()), 200)  # guards accidental truncation

        # 提交时先检查组别，未选组别不要弹签名窗口
        sig = self.client_scripts["Quality Inspection: signature"]
        self.assertIn('if (!(frm.doc.workshop || "").trim())', sig)
        self.assertIn('frappe.msgprint(__("请选择组别 Please select group"))', sig)
        before_submit = sig[sig.index("before_submit: function (frm)"):]
        self.assertLess(before_submit.index("请选择组别"), before_submit.index("frappe.qc_sign.open(frm)"))

    def test_print_format_labels_and_blank_checked_sample(self):
        pf = next(p for p in self.data["Print Format"] if p["name"] == "QC 验货报告（毛衫）")
        html = pf["html"]
        self.assertIn("AQL样本数 AQL Sample Size", html)
        self.assertIn("抽查样本数", html)
        self.assertIn("doc.aql_sample_size", html)
        self.assertIn("doc.sample_size or doc.aql_sample_size or 1", html)
        self.assertNotIn("查货件数", html)

    def test_print_format_shows_work_group_and_grouped_defective_pieces_summary(self):
        pf = next(p for p in self.data["Print Format"] if p["name"] == "QC 验货报告（毛衫）")
        html = pf["html"]
        self.assertIn('<td class="lbl">组别</td>', html)
        self.assertIn("doc.workshop", html)
        self.assertNotIn('<td class="lbl">工厂</td>', html)
        self.assertIn("疵品列表 / DEFECTIVE PIECES", html)
        self.assertIn("总疵品数 / 总百分比", html)
        self.assertIn("not (row.is_child|int)", html)
        self.assertNotIn("疵点记录 / DEFECTS FOUND", html)
        self.assertIn("验货报告 - 图片 / PHOTOS", html)
        self.assertRegex(
            html,
            r'(?s)<thead>\s*<tr><td class="sec" colspan="6">疵品列表 / DEFECTIVE PIECES</td></tr>\s*<tr>.*?NO\..*?图片</td>\s*</tr>\s*</thead>\s*<tbody>',
        )
        self.assertRegex(
            html,
            r'(?s)<thead>\s*<tr><td class="sec" colspan="5">核对项目 / CHECK POINTS</td></tr>\s*<tr>.*?NO\..*?图</td>\s*</tr>\s*</thead>\s*<tbody>',
        )

        if jinja2 is None:
            self.skipTest("jinja2 not installed")

        env = jinja2.Environment()
        template = env.from_string(html)

        def make_frappe():
            def get_value(doctype, name, field, as_dict=False):
                if doctype == "QC Defect":
                    return {"defect_name_en": f"{name} EN", "defect_name_zh": f"{name} 中文"}
                return ""

            return SimpleNamespace(
                db=SimpleNamespace(get_value=get_value),
                utils=SimpleNamespace(
                    get_datetime=lambda v: None,
                    formatdate=lambda v: str(v or ""),
                    get_url=lambda: "http://localhost",
                ),
            )

        def make_doc(**overrides):
            defaults = dict(
                company="EXAMPLE CASHMERE TEXTILE",
                name="QA.2026.0001",
                inspection_stage="中期 In-line",
                lot_no="LOT-1",
                owner="qc@example.com",
                creation=None,
                customer="CUST",
                po_no="PO-1",
                customer_style="STYLE-1",
                style_desc="Pullover",
                workshop="",
                item_code="ITEM-1",
                sizes="S-L",
                colours="BLK",
                ship_qty=1000,
                progress_pct=50,
                knitting_progress="",
                expected_completion_date=None,
                sample_size=200,
                aql_sample_size=200,
                cartons="1-5",
                aql_major=2.5,
                aql_minor=4.0,
                inspection_level="II",
                ac_major=10,
                re_major=11,
                ac_minor=14,
                re_minor=15,
                critical_count=0,
                major_count=0,
                minor_count=0,
                weight_req="",
                weight_act="",
                lot_qty=1000,
                report_status="合格 Pass",
                production_order="PO-PROD-1",
                reference_type="",
                reference_name="",
                modified=None,
                checklist=[],
                defect_log=[],
                qc_verdict="PASS",
                remarks="",
                qc_inspector="QC User",
                qc_signature="",
                supervisor_signed_by="",
                supervisor_signed_on=None,
                supervisor_signature="",
                size_chart_images=[],
            )
            defaults.update(overrides)
            return SimpleNamespace(**defaults)

        # Case A: defective-piece rows grouped by (defect, effective_category), child rows excluded
        doc_a = make_doc(
            workshop="A",
            sample_size=200,
            defect_log=[
                SimpleNamespace(
                    defect="FPMJ-02", is_child=0, qty=5, category="Major",
                    category_override="", remark="领口", photo=None, idx=1,
                ),
                SimpleNamespace(
                    defect="KNMJ-07", is_child=1, qty=1, category="Major",
                    category_override="", remark="", photo=None, idx=2,
                ),
                SimpleNamespace(
                    defect="FPMJ-02", is_child=1, qty=1, category="Major",
                    category_override="", remark="", photo=None, idx=3,
                ),
                SimpleNamespace(
                    defect="KNMJ-01", is_child=0, qty=1, category="Major",
                    category_override="", remark="", photo=None, idx=4,
                ),
                SimpleNamespace(
                    defect="FPMJ-02", is_child=0, qty=3, category="Major",
                    category_override="", remark="袖口", photo="/files/fpmj02.jpg", idx=5,
                ),
            ],
        )
        rendered_a = template.render(doc=doc_a, frappe=make_frappe())
        self.assertRegex(rendered_a, r'<td class="lbl">组别</td>\s*<td>A</td>')
        table_a = rendered_a[
            rendered_a.index("疵品列表 / DEFECTIVE PIECES"):rendered_a.index("判定 / RESULT")
        ]
        self.assertIn("FPMJ-02 EN（FPMJ-02 中文）", table_a)
        self.assertIn("领口；袖口", table_a)
        self.assertIn("KNMJ-01 EN（KNMJ-01 中文）", table_a)
        self.assertNotIn("KNMJ-07", table_a)
        self.assertIn('<td class="c">8</td>', table_a)
        self.assertIn('<td class="c">4.00%</td>', table_a)
        self.assertIn('<td class="c">1</td>', table_a)
        self.assertIn('<td class="c">0.50%</td>', table_a)
        self.assertIn('<td class="c">✓</td>', table_a)
        self.assertRegex(
            table_a,
            r'总疵品数 / 总百分比</td>\s*<td class="c">9</td>\s*<td class="c">4.50%</td>',
        )

        # Case B: empty defect_log
        doc_b = make_doc(workshop="S", sample_size=30, defect_log=[])
        rendered_b = template.render(doc=doc_b, frappe=make_frappe())
        self.assertRegex(rendered_b, r'<td class="lbl">组别</td>\s*<td>S</td>')
        table_b = rendered_b[
            rendered_b.index("疵品列表 / DEFECTIVE PIECES"):rendered_b.index("判定 / RESULT")
        ]
        self.assertIn("无疵品记录 / No defective piece recorded", table_b)
        self.assertRegex(
            table_b,
            r'总疵品数 / 总百分比</td>\s*<td class="c">0</td>\s*<td class="c">0.00%</td>',
        )


if __name__ == "__main__":
    unittest.main()
