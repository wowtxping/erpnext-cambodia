"""Separate statistics: defective pieces vs defect points.

- 次品数（defective pieces） = covered piece numbers deduplicated, worst grade each.
- 疵点数（defect points） = SUM(QC Defect Log.defect_qty) over all rows; the second
  quantity on each row is editable and defaults to the defective-piece count.

Pins the dashboard API, the dashboard labels and the three QC reports.
"""

import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "fixtures" / "customisations.json"
API_PY = ROOT / "apps" / "knitwear_qc" / "knitwear_qc" / "api.py"
PAGE_JS = (
    ROOT / "apps" / "knitwear_qc" / "knitwear_qc" / "qc_dashboards" / "page"
    / "worker_quality_dashboard" / "worker_quality_dashboard.js"
)


def report(name):
    data = json.loads(FIXTURES.read_text(encoding="utf-8"))
    for row in data["Report"]:
        if row.get("name") == name:
            return row
    raise AssertionError(f"missing report {name}")


class DefectMetricsSplitTests(unittest.TestCase):
    def test_api_sums_defect_points_directly(self):
        src = API_PY.read_text(encoding="utf-8")
        self.assertIn("SUM(IFNULL(defect_qty, 0)) AS defect_qty", src)
        self.assertIn("SUM(IFNULL(dl.defect_qty, 0)) AS qty", src)
        self.assertNotIn("group_qty", src)
        self.assertIn("SUM(IFNULL(d.defect_qty, 0)) AS defects", src)

    def test_daily_report_exposes_both_metrics(self):
        query = report("QC 每日质量数据")["query"]
        for column in ("`次品数量（件）`", "`次品率（%%）`", "`疵点数量（个）`", "`疵点率（%%）`"):
            self.assertIn(column, query)
        self.assertIn("sum(ifnull(defect_qty,0)) as defect_points", query)

    def test_defect_ranking_counts_defect_points(self):
        query = report("QC 疵点排行")["query"]
        self.assertIn("`疵点数量（个）`", query)
        self.assertIn("sum(ifnull(d.defect_qty,0))", query)
        self.assertNotIn("group_qty", query)

    def test_trend_report_has_both_metric_columns(self):
        row = report("QC 质量趋势（日周月）")
        script = row["report_script"]
        for token in ("as total_defective", "as defective_rate", "as total_defects", "as defect_rate", "as defect_points"):
            self.assertIn(token, script)
        fields = [c["fieldname"] for c in row["columns"]]
        self.assertIn("total_defective", fields)
        self.assertIn("defective_rate", fields)
        self.assertIn("total_defects", fields)
        self.assertLess(fields.index("total_defective"), fields.index("total_defects"))

    def test_dashboard_labels_describe_both_metrics(self):
        js = PAGE_JS.read_text(encoding="utf-8")
        self.assertIn("疵点数量合计", js)
        self.assertIn("疵点数 ÷ 样本件数", js)
        self.assertIn("疵品件数 ÷ 样本件数", js)
        self.assertIn("疵点率 = 疵点数 ÷ 样本件数 × 100%", js)


if __name__ == "__main__":
    unittest.main()
