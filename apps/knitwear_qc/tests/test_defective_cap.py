"""疵品数 (defective pieces) cannot exceed 抽查样本数 (sample_size).

- 疵品数 = sum of qty over 添加疵品 rows (is_child = 0); 疵点数 (defect_qty) is
  never capped, a piece may carry many defect points.
- Client: 添加疵品 refuses to open the picker once the sample is full, editing a
  piece group's qty is clamped, lowering the sample warns, and save is blocked.
- Server (Knitwear QC verdict, Before Save) throws the same rule.

Offline checks over the customisation sources, plus a behavioural run of the
server rule.
"""

import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "fixtures" / "customisations.json"


def fixture(section, name):
    data = json.loads(FIXTURES.read_text(encoding="utf-8"))
    for row in data[section]:
        if row.get("name") == name:
            return row
    raise AssertionError(f"missing {section}: {name}")


class DefectiveCapClientTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = fixture("Client Script", "Quality Inspection: defect by grade")["script"]

    def test_counts_only_piece_rows(self):
        self.assertIn("frappe.qc_picker.count_defective_pieces = function (frm, override) {", self.js)
        body = self.js.split("frappe.qc_picker.count_defective_pieces = function", 1)[1].split("};", 1)[0]
        self.assertIn("if (parseInt(r.is_child || 0, 10)) return;", body)
        self.assertNotIn("defect_qty", body)

    def test_cap_is_sample_size(self):
        self.assertIn("return parseInt(frm.doc.sample_size || 0, 10) || 0;", self.js)

    def test_add_garment_button_checks_before_picker(self):
        self.assertIn(
            '"＋ 添加疵品 Add Garment"), function () {\n\t\tif (!frappe.qc_picker.can_add_garment(frm)) return;',
            self.js,
        )
        self.assertIn("if (!is_child && !frappe.qc_picker.can_add_garment(frm)) return;", self.js)
        self.assertIn("不能再添加疵品", self.js)

    def test_add_defect_is_not_capped(self):
        self.assertIn(
            '"＋ 添加疵点 Add Defect"), function () {\n\t\tfrappe.qc_picker.open(frm, null, null, { new_garment: false });',
            self.js,
        )

    def test_qty_edit_is_clamped(self):
        self.assertIn("var allowed = Math.max(1, qty - (total - cap));", self.js)
        self.assertIn('frappe.model.set_value(cdt, cdn, "qty", allowed);', self.js)

    def test_save_is_blocked(self):
        validate = self.js.split("\tvalidate: function (frm) {", 1)[1].split("\t},", 1)[0]
        self.assertIn("if (cap && total > cap) {", validate)
        self.assertIn("frappe.throw(", validate)

    def test_lowering_sample_warns(self):
        self.assertIn("请减少疵品或改大抽查样本数，否则不能保存", self.js)


class _Row(dict):
    __getattr__ = dict.get


class DefectiveCapServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        src = fixture("Server Script", "Knitwear QC verdict")["script"]
        start = src.index("# --- 疵品数 (defective pieces) can never exceed")
        end = src.index("# --- acceptance numbers")
        cls.block = src[start:end]

    def run_rule(self, rows, sample_size, docstatus=0):
        class Thrown(Exception):
            pass

        class FakeFrappe:
            @staticmethod
            def throw(msg, title=None):
                raise Thrown(msg)

        doc = _Row(docstatus=docstatus, sample_size=sample_size)
        env = {"doc": doc, "log": [_Row(r) for r in rows], "frappe": FakeFrappe}
        try:
            exec(self.block, env)
        except Thrown as e:
            return str(e)
        return None

    def test_within_sample_passes(self):
        rows = [{"qty": 3, "garment_no": 1}, {"qty": 1, "garment_no": 1, "is_child": 1},
                {"qty": 2, "garment_no": 4}]
        self.assertIsNone(self.run_rule(rows, 5))

    def test_over_sample_throws(self):
        rows = [{"qty": 4, "garment_no": 1}, {"qty": 2, "garment_no": 5}]
        msg = self.run_rule(rows, 5)
        self.assertIn("疵品数不能超过抽查样本数（6 / 5）", msg)

    def test_child_rows_and_defect_points_do_not_count(self):
        rows = [{"qty": 2, "defect_qty": 40, "garment_no": 1}]
        rows += [{"qty": 1, "defect_qty": 9, "garment_no": 1, "is_child": 1}] * 10
        self.assertIsNone(self.run_rule(rows, 2))

    def test_blank_sample_is_not_capped(self):
        self.assertIsNone(self.run_rule([{"qty": 50, "garment_no": 1}], 0))

    def test_rule_runs_before_acceptance_numbers(self):
        src = fixture("Server Script", "Knitwear QC verdict")["script"]
        self.assertLess(src.index("had_empty_sample ="), src.index("defective_total = 0"))


if __name__ == "__main__":
    unittest.main()
