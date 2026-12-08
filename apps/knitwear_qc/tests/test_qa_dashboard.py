import importlib.util
import sys
from datetime import date, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[3]
API_PY = ROOT / "apps" / "knitwear_qc" / "knitwear_qc" / "api.py"
PAGE_JS = ROOT / "apps" / "knitwear_qc" / "knitwear_qc" / "qc_dashboards" / "page" / "worker_quality_dashboard" / "worker_quality_dashboard.js"


class QADashboardRankingTests(unittest.TestCase):
    def test_api_aggregates_by_style_customer_qc_with_uncapped_defects(self):
        src = API_PY.read_text(encoding="utf-8")
        for expected in (
            "IFNULL(NULLIF(qi.customer_style, ''), '未填写 -') AS customer_style",
            "IFNULL(NULLIF(qi.customer, ''), '未填写 -') AS customer",
            "IFNULL(NULLIF(qi.qc_inspector, ''), '未填写 Unassigned') AS qc",
            "SUM(IFNULL(d.defect_qty, 0)) AS defects",
            "AS defective_qty",
            "COALESCE(NULLIF(qi.workshop, ''), 'A') AS work_group",
            "GROUP BY customer_style, customer, work_group, qc",
            'flt(r["defects"]) / r["sample"] * 100',
            'flt(r["defective"]) / r["sample"] * 100',
            'qc_count = len({r["qc"] for r in rows})',
            '"defects": total_defects',
            '"defective": total_defective',
            '"defective_rate":',
        ):
            self.assertIn(expected, src)

    def test_dashboard_js_displays_eight_columns_and_defect_rate_ranking(self):
        js = PAGE_JS.read_text(encoding="utf-8")
        self.assertIn('<h4>${bi("不良率排名", "Ranking")}</h4>', js)
        self.assertNotIn("QC 不良件率排名", js)
        for col in ("编号", "客人款号", "客人", "组别", "样本件数", "疵品数", "疵品率", "疵点数", "疵点率", "查货QC", "单据数量"):
            self.assertIn(col, js)
        for kpi in (".wqd-t-sample", ".wqd-t-defective", ".wqd-t-defective-rate", ".wqd-t-defects", ".wqd-t-rate"):
            self.assertIn(kpi, js)
        for mobile_sel in (
            ".wqd-style",
            ".wqd-customer",
            ".wqd-group",
            ".wqd-qc",
            ".wqd-rate-cell",
            "td:nth-child(5)",
            "td:nth-child(6)",
            ".wqd-drate",
            "td:nth-child(8)",
            "td:nth-child(11)",
        ):
            self.assertIn(mobile_sel, js)
        self.assertIn('bi("组别", "Work group")', js)
        self.assertIn('label("全部组别", "All work groups")', js)
        self.assertIn("WORK_GROUP_ROWS", js)
        self.assertIn("wqd-th-customer", js)
        self.assertIn("wqd-th-drate", js)
        self.assertNotIn("工场 Workshop", js)
        self.assertNotIn("全部工场 All", js)

        api_src = API_PY.read_text(encoding="utf-8")
        self.assertIn("WORK_GROUP_ROWS", api_src)
        self.assertIn('"work_groups": list(WORK_GROUPS)', api_src)
        self.assertIn("COALESCE(NULLIF(qi.workshop, ''), 'A')\"),", api_src)
        self.assertIn('where.append(f"{column} IN %({key})s")', api_src)

    def test_top_bar_layout_and_trilingual_defect_names(self):
        js = PAGE_JS.read_text(encoding="utf-8")
        self.assertIn('<div class="wqd-status-group">', js)
        self.assertLess(js.index('<div class="wqd-updated">'), js.index('<div class="wqd-status">'))
        self.assertIn('<div class="wqd-actions">', js)
        self.assertIn('class="btn btn-default btn-sm wqd-refresh"', js)
        self.assertIn('class="btn btn-default btn-sm wqd-full"', js)
        self.assertIn('title="${label("刷新", "Refresh")}"', js)
        self.assertIn('title="${label("全屏", "Fullscreen")}"', js)
        self.assertIn('<div class="wqd-details">', js)
        self.assertNotIn('wqd-toggle-filters', js)
        for zh, en in (
            ("今天", "Today"), ("本周", "This week"), ("款号", "Style"),
            ("QA组", "QA group"), ("生产组", "Production group"), ("组别", "Work group"),
            ("开始日期", "From"), ("结束日期", "To"), ("验货阶段", "Inspection stage"),
        ):
            self.assertIn(f'bi("{zh}", "{en}")', js)
        # defect mix names: code+zh / en / kh on separate lines
        for cls in ('class="l1"', 'class="l2"', 'class="l3"'):
            self.assertIn(cls, js)
        self.assertIn("d.name_kh", js)
        api_src = API_PY.read_text(encoding="utf-8")
        self.assertIn("IFNULL(qd.defect_name_kh, '') AS name_kh", api_src)
        self.assertIn("GROUP BY code, name_zh, name_en, name_kh, category", api_src)

    def test_kpi_cards_render_zh_and_en_on_separate_lines(self):
        js = PAGE_JS.read_text(encoding="utf-8")
        self.assertIn(".wqd-kpi .k span, .wqd-kpi .s span { display:block; }", js)
        for zh, en in (
            ("样本件数", "SAMPLES"),
            ("疵品数", "DEFECTIVE"),
            ("疵品率", "DEFECTIVE RATE"),
            ("疵点数", "DEFECTS"),
            ("疵点率", "DEFECT RATE"),
            ("看板 QC 人数", "QC HEADCOUNT"),
        ):
            self.assertIn(f'<span>{zh}</span><span class="en">{en}</span>', js)
        for zh, en in (
            ("抽检样本", "Sampled pieces"),
            ("疵品件数合计", "Defective pieces"),
            ("疵品数 ÷ 样本件数", "Defective ÷ Samples"),
            ("疵点数量合计", "Total defect points"),
            ("疵点数 ÷ 样本件数", "Defects ÷ Samples"),
            ("QC 人数 · 单据数", "QCs · Documents"),
        ):
            self.assertIn(f'<span>{zh}</span><span class="en">{en}</span>', js)


class QADashboardFilterTests(unittest.TestCase):
    def load_api(self, frappe, site_date):
        utils = SimpleNamespace(
            today=lambda: site_date.isoformat(),
            getdate=lambda value: value if isinstance(value, date) else date.fromisoformat(value),
            add_days=lambda value, days: value + timedelta(days=days),
            now_datetime=lambda: datetime(2026, 12, 2),
            cint=int,
            flt=float,
        )
        spec = importlib.util.spec_from_file_location("qa_dashboard_api_test", API_PY)
        api = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"frappe": frappe, "frappe.utils": utils}):
            spec.loader.exec_module(api)
        api._guard = lambda: None
        return api

    def test_today_and_week_use_site_date_and_apply_filters_to_both_queries(self):
        site_date = date(2026, 12, 2)
        calls = []

        def sql(query, parameters, *, as_dict):
            calls.append((query, dict(parameters)))
            return []

        frappe = SimpleNamespace(
            _=lambda message: message,
            whitelist=lambda: lambda function: function,
            db=SimpleNamespace(sql=sql),
        )
        api = self.load_api(frappe, site_date)

        for period, start in (("today", site_date), ("week", date(2026, 11, 30))):
            with self.subTest(period=period):
                calls.clear()
                result = api.get_worker_quality_dashboard(
                    period=period, style="STYLE A", inspector='["QC 1", "QC 2"]', workshop=["A", "S", "A"],
                    customer='["CUST"]',
                )
                self.assertEqual(result["filters"]["from_date"], start.isoformat())
                self.assertEqual(result["filters"]["to_date"], site_date.isoformat())
                self.assertEqual(result["totals"]["inspections"], 0)
                self.assertEqual(len(calls), 2)
                for query, parameters in calls:
                    self.assertIn("qi.customer_style IN %(style)s", query)
                    self.assertIn("qi.customer IN %(customer)s", query)
                    self.assertIn("qi.qc_inspector IN %(inspector)s", query)
                    self.assertIn("COALESCE(NULLIF(qi.workshop, ''), 'A') IN %(workshop)s", query)
                    self.assertEqual(parameters, {
                        "from_date": start, "to_date": site_date, "style": ("STYLE A",),
                        "customer": ("CUST",), "inspector": ("QC 1", "QC 2"), "workshop": ("A", "S"),
                    })
                self.assertEqual(result["filters"]["inspector"], ["QC 1", "QC 2"])
                self.assertEqual(result["filters"]["workshop"], ["A", "S"])

    def test_empty_multi_filters_add_no_conditions(self):
        calls = []

        def sql(query, parameters, *, as_dict):
            calls.append((query, dict(parameters)))
            return []

        frappe = SimpleNamespace(
            _=lambda message: message,
            whitelist=lambda: lambda function: function,
            db=SimpleNamespace(sql=sql),
        )
        api = self.load_api(frappe, date(2026, 12, 2))
        api.get_worker_quality_dashboard(period="today", style="[]", customer="", inspector=None, workshop=[])
        for query, parameters in calls:
            self.assertNotIn(" IN %(", query)
            self.assertEqual(set(parameters), {"from_date", "to_date"})
        self.assertEqual(api._filter_values(' ["A", "", " B "] '), ["A", "B"])
        self.assertEqual(api._filter_values("[bad"), ["[bad"])


    def test_filter_choices_count_only_submitted_reports_in_normalized_period(self):
        def get_list(doctype, *, filters, fields, group_by, order_by, limit_page_length):
            self.assertEqual(doctype, "Quality Inspection")
            self.assertEqual(filters, {
                "docstatus": 1,
                "report_date": ["between", [date(2026, 11, 30), date(2026, 12, 2)]]
            })
            self.assertIn({"COUNT": "name", "as": "n"}, fields)
            self.assertEqual(limit_page_length, 0)
            if group_by == "workshop":
                return [{"workshop": None, "n": 2}, {"workshop": "A", "n": 3}, {"workshop": "S", "n": 1}]
            if group_by == "customer":
                self.assertEqual(order_by, "latest_report_date desc, customer asc")
                return [{"customer": "C1", "n": 4, "latest_report_date": date(2026, 12, 2)}, {"customer": " ", "n": 2}]
            self.assertEqual(group_by, "customer_style")
            self.assertEqual(order_by, "latest_report_date desc, customer_style asc")
            return [
                {"customer_style": "NEW", "n": 3, "latest_report_date": date(2026, 12, 2)},
                {"customer_style": "OLD", "n": 1, "latest_report_date": date(2026, 12, 1)},
                {"customer_style": "", "n": 2, "latest_report_date": date(2026, 11, 30)},
            ]

        frappe = SimpleNamespace(
            _=lambda message: message,
            whitelist=lambda: lambda function: function,
            get_list=get_list,
        )
        api = self.load_api(frappe, date(2026, 12, 2))
        groups = api.get_dashboard_filter_counts("workshop", from_date="2026-12-02", to_date="2026-11-30")
        self.assertEqual(groups["rows"], [{"value": "A", "n": 5}, {"value": "S", "n": 1}])
        self.assertEqual(groups["total"], 6)
        self.assertEqual(groups["from_date"], "2026-11-30")
        customers = api.get_dashboard_filter_counts("customer", period="week")
        self.assertEqual([(row["value"], row["n"]) for row in customers["rows"]], [("C1", 4)])
        styles = api.get_dashboard_filter_counts("style", period="week")
        self.assertEqual([(row["value"], row["n"]) for row in styles["rows"]], [("NEW", 3), ("OLD", 1)])
        self.assertEqual(styles["total"], 6)


class QADashboardMultiSelectUITests(unittest.TestCase):
    def test_customer_button_multi_select_dialog_and_clear_button(self):
        js = PAGE_JS.read_text(encoding="utf-8")
        self.assertIn('class="btn btn-default btn-sm wqd-pick-customer"', js)
        self.assertIn('bi("客户", "Customer")', js)
        self.assertIn('me.pickFilter("customer")', js)
        self.assertIn('class="btn btn-default btn-sm wqd-clear" disabled', js)
        self.assertIn('bi("清空筛选", "Clear filters")', js)
        self.assertIn("me.clearFilters()", js)
        # multi-select dialog: toggled set + Apply button
        self.assertIn("var picked = new Set(current);", js)
        self.assertIn('primary_action_label: label("确定", "Apply")', js)
        self.assertIn("picked.delete(value)", js)
        # QA and production picks are kept separately and combined
        self.assertIn("this.inspectorPicks.qa.concat(this.inspectorPicks.production)", js)
        # arrays sent as JSON lists
        self.assertIn("JSON.stringify(value)", js)

    def test_defect_columns_come_before_defective_columns(self):
        js = PAGE_JS.read_text(encoding="utf-8")
        head = js[js.index('<table class="wqd-table">'):js.index("</thead>")]
        order = [head.index(f'bi("{t}"') for t in ("样本件数", "疵点数", "疵点率", "疵品数", "疵品率")]
        self.assertEqual(order, sorted(order))
        body = js[js.index("rows.map(function (r)"):]
        cells = [body.index(t) for t in ('biAttr("疵点数"', 'class="wqd-rate-cell"', 'biAttr("疵品数"', 'biAttr("疵品率"')]
        self.assertEqual(cells, sorted(cells))
        kpis = [js.index(f"<span>{k}</span><span class=\"en\">") for k in ("疵点数", "疵点率", "疵品数", "疵品率")]
        self.assertEqual(kpis, sorted(kpis))

    def test_inspector_dialogs_offer_whole_group_buttons(self):
        js = PAGE_JS.read_text(encoding="utf-8")
        self.assertNotIn("全部质检员", js)
        self.assertIn('label("全部QA组", "Whole QA group")', js)
        self.assertIn('label("全部生产组", "Whole production group")', js)
        self.assertIn("groupMembers.forEach(name => picked.add(name))", js)

    def test_mobile_card_puts_both_rates_side_by_side(self):
        js = PAGE_JS.read_text(encoding="utf-8")
        self.assertIn(".wqd-wrap .wqd-table .wqd-rate-cell { grid-row:2; grid-column:1 / 7; }", js)
        self.assertIn(".wqd-wrap .wqd-table .wqd-drate { grid-row:2; grid-column:7 / 13; }", js)
        self.assertIn('class="wqd-rate-cell" data-label="\' + biAttr("疵点率", "Defect rate") + \'"', js)

    def test_defective_rate_renamed_and_has_bar(self):
        js = PAGE_JS.read_text(encoding="utf-8")
        self.assertNotIn("次品", js)
        self.assertIn('<th class="wqd-th-drate">\' + bi("疵品率", "Defective rate") + \'</th>', js)
        self.assertIn('biAttr("疵品率", "Defective rate")', js)
        self.assertIn("(defectiveRate / maxDefectiveRate) * 100", js)
        self.assertIn("workshop: [], style: [], customer: [], inspector: []", js)


class QADashboardBilingualAndRateColourTests(unittest.TestCase):
    def test_titles_and_columns_show_english_on_its_own_line(self):
        js = PAGE_JS.read_text(encoding="utf-8")
        self.assertIn("var bi = (zh, en) => esc(zh) + '<span class=\"wqd-en\">' + esc(en) + \"</span>\";", js)
        self.assertIn(".wqd-en { display:block;", js)
        self.assertIn('var PAGE_TITLE = "QA品质实时看板 QA Quality Dashboard";', js)
        self.assertIn('.addClass("wqd-title").html(bi("QA品质实时看板", "QA Quality Dashboard"))', js)
        self.assertIn("page.render_breadcrumbs = function ()", js)
        self.assertIn('bi("主要疵点类型", "Top defects")', js)
        for zh, en in (
            ("编号", "No."), ("客人款号", "Style"), ("客人", "Customer"), ("组别", "Group"),
            ("样本件数", "Samples"), ("疵点数", "Defects"), ("疵点率", "Defect rate"),
            ("疵品数", "Defective"), ("疵品率", "Defective rate"), ("查货QC", "QC"), ("单据数量", "Reports"),
        ):
            self.assertIn(f'bi("{zh}", "{en}")', js)
        for zh, en in (("客人", "Customer"), ("样本件数", "Samples"), ("单据数量", "Reports")):
            self.assertIn(f'biAttr("{zh}", "{en}")', js)
        self.assertIn("white-space:pre-line", js)
        for zh, en in (("按款号筛选", "Filter by style"), ("选择组别", "Select work group")):
            self.assertIn(f'bi("{zh}", "{en}")', js)

    def test_rates_green_at_or_below_eight_percent(self):
        js = PAGE_JS.read_text(encoding="utf-8")
        self.assertIn("var RATE_LIMIT = 8;", js)
        self.assertIn("Number((rate || 0).toFixed(2)) > RATE_LIMIT", js)
        self.assertNotIn("> 5 ?", js)
        self.assertEqual(js.count("rateColor(r.rate)"), 2)
        self.assertEqual(js.count("rateColor(defectiveRate)"), 2)
        self.assertIn('toggleClass("bad", rateBad(t.rate))', js)
        self.assertIn('toggleClass("bad", rateBad(totalDefectiveRate))', js)
        self.assertNotIn('<div class="wqd-kpi bad"><div class="k"><span>疵点率</span>', js)
