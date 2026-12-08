"""Regression tests for Quality Inspection AQL standard (AQL 2.5 vs AQL 1.5)."""

from __future__ import annotations

import json
import pathlib
from types import SimpleNamespace
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "fixtures" / "customisations.json"


class _FakeDb:
    @staticmethod
    def get_value(_doctype, _name, field):
        if field == "full_name":
            return "QC User"
        return 0


class _Doc(dict):
    def __getattr__(self, key):
        return self.get(key)

    def __setattr__(self, key, value):
        self[key] = value


def _exec_verdict_script(script_src: str, doc: _Doc) -> _Doc:
    fake_frappe = SimpleNamespace(
        db=_FakeDb(),
        session=SimpleNamespace(user="qc@example.com"),
        get_doc=lambda *_args, **_kwargs: _Doc(),
    )
    ns = {"frappe": fake_frappe, "doc": doc}
    exec(compile(script_src, "Knitwear QC verdict", "exec"), ns)
    return doc


class QcAqlStandardTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(FIXTURES.read_text(encoding="utf-8"))
        self.custom_fields = {
            c["name"]: c for c in self.data["Custom Field"] if c.get("dt") == "Quality Inspection"
        }
        self.setters = {p["name"]: p for p in self.data["Property Setter"]}
        self.client_scripts = {c["name"]: c["script"] for c in self.data["Client Script"]}
        self.server_scripts = {s["name"]: s["script"] for s in self.data["Server Script"]}

    def test_aql_standard_replaces_inspection_level_visibility(self):
        lvl = self.custom_fields["Quality Inspection-inspection_level"]
        self.assertEqual(lvl.get("hidden"), 1)

        std = self.custom_fields["Quality Inspection-aql_standard"]
        self.assertEqual(std["dt"], "Quality Inspection")
        self.assertEqual(std["fieldname"], "aql_standard")
        self.assertEqual(std["fieldtype"], "Select")
        self.assertEqual(std["options"], "AQL 2.5\nAQL 1.5")
        self.assertEqual(std["default"], "AQL 2.5")
        self.assertEqual(std.get("hidden"), 0)
        self.assertEqual(std.get("read_only"), 0)
        self.assertEqual(std["insert_after"], "inspection_level")

        order = json.loads(self.setters["Quality Inspection-main-field_order"]["value"])
        lvl_idx = order.index("inspection_level")
        self.assertEqual(order[lvl_idx + 1], "aql_standard")

    def test_client_scripts_hide_inspection_level_and_sync_aql_standard(self):
        autofill = self.client_scripts["Quality Inspection: autofill from PO"]
        self.assertIn('frm.toggle_display("inspection_level", false);', autofill)
        toggle_block = autofill.split('frm.toggle_display("aql_section", !isPanel);', 1)[1].split("!isPanel", 1)[0]
        self.assertIn('"aql_standard"', toggle_block)
        self.assertNotIn('"inspection_level"', toggle_block)

        sample_js = self.client_scripts["Knitwear QI sample size"]
        for token in (
            "aql_standard: function (frm) { qc_apply_aql_standard(frm); }",
            "function qc_ensure_aql_standard(frm)",
            "function qc_apply_aql_standard(frm)",
            "frappe.qc_picker.render_defect_counts(frm)",
        ):
            self.assertIn(token, sample_js)

        grade_js = self.client_scripts["Quality Inspection: defect by grade"]
        self.assertIn("aql_standard: function (frm)", grade_js)

    def test_verdict_script_updates_ac_re_and_verdict_between_aql_25_and_15(self):
        script = self.server_scripts["Knitwear QC verdict"]

        def run_case(sample_size: int, aql_standard: str, major_pcs: int) -> _Doc:
            doc = _Doc(
                doctype="Quality Inspection",
                docstatus=0,
                inspection_stage="中期 In-line",
                sample_size=sample_size,
                lot_qty=500,
                aql_standard=aql_standard,
                defect_log=[
                    _Doc(item_no=i + 1, is_child=0, qty=1, defect_qty=1, category="Major")
                    for i in range(major_pcs)
                ],
                readings=[],
                status="Accepted",
                owner="qc@example.com",
                qc_inspector="QC User",
            )
            return _exec_verdict_script(script, doc)

        # Sample = 32 with 2 Major defects: AQL 2.5 allows Ac=2/Re=3 (PASS), AQL 1.5 allows Ac=1/Re=2 (FAIL)
        doc_25 = run_case(32, "AQL 2.5", 2)
        self.assertEqual((doc_25.aql_major, doc_25.aql_minor), (2.5, 2.5))
        self.assertEqual((doc_25.ac_major, doc_25.re_major), (2, 3))
        self.assertEqual((doc_25.ac_minor, doc_25.re_minor), (2, 3))
        self.assertEqual(doc_25.qc_verdict, "PASS")
        self.assertEqual(doc_25.report_status, "接受")

        doc_15 = run_case(32, "AQL 1.5", 2)
        self.assertEqual((doc_15.aql_major, doc_15.aql_minor), (1.5, 1.5))
        self.assertEqual((doc_15.ac_major, doc_15.re_major), (1, 2))
        self.assertEqual((doc_15.ac_minor, doc_15.re_minor), (1, 2))
        self.assertEqual(doc_15.qc_verdict, "FAIL")
        self.assertEqual(doc_15.report_status, "不接受")

        expected = [
            (50, (3, 4), (2, 3)),
            (80, (5, 6), (3, 4)),
            (125, (7, 8), (5, 6)),
            (200, (10, 11), (7, 8)),
        ]
        for sample_n, ac_re_25, ac_re_15 in expected:
            d25 = run_case(sample_n, "AQL 2.5", 0)
            d15 = run_case(sample_n, "AQL 1.5", 0)
            self.assertEqual((d25.ac_major, d25.re_major), ac_re_25)
            self.assertEqual((d15.ac_major, d15.re_major), ac_re_15)

        build_ss = self.server_scripts["QC build from PO"]
        self.assertIn('"aql_standard": "AQL 2.5"', build_ss)


if __name__ == "__main__":
    unittest.main()
