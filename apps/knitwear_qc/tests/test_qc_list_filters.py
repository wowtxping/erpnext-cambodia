import json
import pathlib
import unittest
from types import SimpleNamespace


ROOT = pathlib.Path(__file__).resolve().parents[3]


def _load_customisations() -> dict:
    return json.loads((ROOT / "fixtures" / "customisations.json").read_text(encoding="utf-8"))


def _get_list_script() -> str:
    data = _load_customisations()
    for cs in data.get("Client Script", []):
        if cs.get("name") == "Quality Inspection: list colours":
            return cs["script"]
    raise AssertionError("Quality Inspection: list colours not found")


class QCListFilterCheckmarksTests(unittest.TestCase):
    def test_compact_quick_filters_are_visible_above_the_results(self):
        script = _get_list_script()
        for expected in (
            'label("全部", "All")',
            'label("今天", "Today")',
            'label("本周", "This Week")',
            'label("本月", "This Month")',
            'label("未签名", "Unsigned")',
            'label("阶段", "Stage")',
            'label("QA组", "QA Group")',
            'label("生产组", "Production Group")',
            'label("客户", "Customer")',
            'label("款号", "Style")',
            '.qc-quick-filters { display: flex; flex-wrap: wrap;',
            'grid-template-columns: repeat(5, minmax(0, 1fr))',
            'min-height: 26px',
            'aria-pressed',
            '" ✓"',
            'listview.qcSyncQuickFilters?.()',
        ):
            self.assertIn(expected, script)
        self.assertNotIn('listview.page.add_button(', script)
        self.assertNotIn('addFilterButton(label("质检员", "QC")', script)

    def test_active_filter_summary_bar_renders_above_list_with_removable_chips(self):
        script = _get_list_script()
        for expected in (
            ".qc-active-filters",
            "renderActiveFilterSummary",
            "formatActiveFilterChip",
            'prependTo($host)',
            'label("已选筛选：", "Active filters:")',
            'label("清空", "Clear")',
        ):
            self.assertIn(expected, script)

    def test_filter_pickers_share_the_compact_mobile_layout(self):
        script = _get_list_script()
        self.assertEqual(script.count('<div class="qc-filter-options'), 4)
        self.assertIn('grid-template-columns: repeat(2, minmax(0, 1fr))', script)
        self.assertIn('font-size: 13px; line-height: 1.25; white-space: normal', script)

    def test_style_picker_uses_existing_report_groups(self):
        script = _get_list_script()
        for expected in (
            'frappe.xcall("qc_style_counts")',
            'makeOptionBtn(r.customer_style, summary',
            'r.n + label(" 份报告", " reports")',
            'frappe.datetime.str_to_user(r.latest_report_date)',
            'toggleFieldFilter("customer_style", value)',
        ):
            self.assertIn(expected, script)

    def test_mobile_card_swaps_qc_inspector_to_row1_and_datetime_to_row3(self):
        script = _get_list_script()
        for expected in (
            '$("#qc-list-css, #qcMobileCss").remove();',
            "@media (min-width: 768px)",
            ".qc-list .list-row .list-row-col[data-fieldname]",
            ".select-like { margin-right: 2px !important; padding: 0 !important; }",
            "grid-template-columns: auto auto minmax(0, 1fr) auto !important",
            ".level-left > .mobile-layout-line,\n  .qc-list .list-row .level-left .mobile-layout { display: contents !important; }",
            # Row 1: ID | QC Inspector | Status
            "display: flex !important; grid-row: 1; grid-column: 1 / 3;",
            '.list-row-col[data-fieldname="qc_inspector"] {\n    display: block !important; grid-row: 1; grid-column: 3;',
            "display: inline-flex !important; grid-row: 1; grid-column: 4;",
            # Row 2: Style | Customer | Report Status
            "display: block !important; grid-row: 2; grid-column: 1;",
            '.list-row-col[data-fieldname="customer"] {\n    display: block !important; grid-row: 2; grid-column: 2 / 4;',
            # Row 3: DateTime | Stage | Signature
            '.list-row-col[data-fieldname="inspection_datetime"] {\n    display: block !important; grid-row: 3; grid-column: 1;',
            '.list-row-col[data-fieldname="inspection_stage"] {\n    display: block !important; grid-row: 3; grid-column: 2 / 4;',
            "display: inline-flex !important; grid-row: 3; grid-column: 4;",
            "@media (max-width: 390px)",
            '.replace(/(:\\d{2}):\\d{2}$/, "$1")',
            'concat(["inspection_datetime", "creation"])',
            "qc-sign-badge",
        ):
            self.assertIn(expected, script)


class QCInspectorCountsTests(unittest.TestCase):
    def setUp(self):
        self.script = next(
            row["script"] for row in _load_customisations()["Server Script"]
            if row["api_method"] == "qc_inspector_counts"
        )

    def test_group_names_and_counts_follow_the_selected_date_range(self):
        qa, prod = "QA组 QA Group", "生产组 Production Group"
        # (inspector, qc_group) -> all-time count; group = the qc_group most of their reports carry
        all_rows = {
            ("Ah Mei", qa): 9, ("AY", qa): 2, ("AY", prod): 1, ("New QA", qa): 1,
            ("Tie QC", qa): 2, ("Tie QC", prod): 2, ("Other QC", prod): 4, ("Other QC", qa): 1,
        }
        totals = {"Ah Mei": 9, "AY": 3, "New QA": 1, "Tie QC": 4, "Other QC": 5}
        rows_by_filters = {
            "[]": all_rows,
            '[["report_date", "Timespan", "today"]]': {("Ah Mei", qa): 1},
            '[["report_date", "Timespan", "this week"]]': {("Ah Mei", qa): 3, ("Other QC", prod): 2},
            '[["report_date", "Timespan", "this month"]]': {("Ah Mei", qa): 7, ("Other QC", prod): 4, ("Other QC", qa): 1},
            '[["report_date", "between", ["2026-11-28", "2026-11-29"]]]': {("Other QC", prod): 1},
        }

        def get_list(doctype, *, filters, fields, group_by, **kwargs):
            self.assertEqual(doctype, "Quality Inspection")
            self.assertIn("qc_group", fields)
            self.assertEqual(group_by, "qc_inspector, qc_group")
            date_filters = [f for f in filters if f[0] != "qc_inspector"]
            rows = rows_by_filters[json.dumps(date_filters)]
            return [
                SimpleNamespace(qc_inspector=name.lower() if date_filters else name, qc_group=group, n=n)
                for (name, group), n in rows.items()
            ]

        for date_filters in rows_by_filters:
            with self.subTest(date_filters=date_filters):
                frappe = SimpleNamespace(form_dict={"date_filters": date_filters}, get_list=get_list, response={})
                exec(self.script, {"frappe": frappe, "json": json})
                rows = frappe.response["message"]
                if date_filters == "[]":
                    expected = totals
                else:
                    expected = {name: 0 for name in totals}
                    for (name, _group), n in rows_by_filters[date_filters].items():
                        expected[name] += n
                self.assertEqual({row["qc_inspector"]: row["n"] for row in rows}, expected)
                # no hard-coded accounts any more: a new QA is in the QA group, ties count as QA
                self.assertEqual({row["qc_inspector"] for row in rows if row["group"] == "qa"},
                                 {"Ah Mei", "AY", "New QA", "Tie QC"})
                self.assertEqual([row["qc_inspector"] for row in rows if row["group"] == "production"], ["Other QC"])
