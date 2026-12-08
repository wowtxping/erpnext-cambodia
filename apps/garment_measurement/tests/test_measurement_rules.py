from pathlib import Path
import sys
import unittest

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))

from garment_measurement.rules import (
	append_sample, breakdown_matrix, breakdown_total, chart_name, lines_to_rows, measurement_value, merge_production,
	order_quantity, ordered_sizes, parse_breakdown_table, size_run_match, sample_rows, split_pasted_text, tolerance_limits, tolerance_summary,
)

SHEET = """PO号\t颜色\t6\t8\t10\t12\t14\t16\t18\t20\t22\t24\t合计
HE8445133\tWhite\t25\t53\t93\t109\t93\t68\t36\t20\t11\t11\t519
HE8445078\tWhite\t161\t467\t705\t809\t584\t410\t85\t11\t9\t9\t3250
HE8445049\tCobalt Blue\t21\t39\t71\t81\t71\t57\t32\t14\t7\t7\t400
HE8445094\tCobalt Blue\t3\t6\t12\t14\t15\t11\t9\t4\t4\t4\t82
HE8445120\tOrange\t14\t25\t45\t51\t45\t36\t20\t9\t5\t5\t255
HE8445081\tOrange\t35\t130\t199\t231\t165\t117\t18\t4\t4\t4\t907
HE8445052\tGreen\t15\t30\t53\t62\t53\t38\t21\t11\t5\t5\t293
HE8445117\tGreen\t100\t297\t453\t520\t378\t267\t78\t11\t9\t9\t2122
总计 TOTAL\t\t374\t1,047\t1631\t1877\t1404\t1004\t299\t84\t54\t54\t7828
"""


class MeasurementRulesTest(unittest.TestCase):
	def test_no_brand_name_leak(self):
		banned = ("chun" + "xue", "春" + "雪")
		for path in APP.rglob("*"):
			if path.is_file() and "__pycache__" not in path.parts:
				with self.subTest(path=path.relative_to(APP)):
					value = str(path.relative_to(APP)) + path.read_text(encoding="utf-8")
					self.assertFalse(any(word in value.lower() for word in banned))

	def test_style_chart_identity_is_scoped_to_customer_and_size(self):
		key = chart_name("Customer A", "Style 10", "M")
		self.assertEqual(key, chart_name("customer a", " Style 10 ", "m"))
		self.assertNotEqual(key, chart_name("Customer B", "Style 10", "M"))
		self.assertNotEqual(key, chart_name("Customer A", "Style 10", "L"))

	def test_breakdown_totals_customer_and_production_quantities(self):
		self.assertEqual(breakdown_total([], [], 100), (0, 0))
		rows = [("", "Blue", "M", 25, 26), ("", "Blue", "L", 50, 50)]
		self.assertEqual(breakdown_total(rows, ["M", "L"], 100), (75, 76))
		# Mismatch with the order quantity is a warning, not an error.
		self.assertEqual(breakdown_total([("P1", "Blue", "M", 101, 101)], ["M"], 100), (101, 101))
		# Extra pieces only: customer 0, production 2.
		self.assertEqual(breakdown_total([("P1", "Blue", "M", 0, 2)], ["M"]), (0, 2))
		# Without a size run any size is accepted; PO separates otherwise equal rows.
		self.assertEqual(breakdown_total([("P1", "Blue", "8", 1, 1), ("P2", "Blue", "8", 2, 2)], []), (3, 3))

	def test_breakdown_rejects_invalid_rows(self):
		for rows in (
			[("", "Blue", "XL", 10, 10)],
			[("P1", "Blue", "M", 10, 10), ("p1", "blue", "m", 10, 10)],
			[("", "Blue", "M", -1, 0)],
			[("", "Blue", "M", 1, -1)],
			[("", "Blue", "M", 0, 0)],
			[("", "", "M", 1, 1)],
		):
			with self.subTest(rows=rows), self.assertRaises(ValueError):
				breakdown_total(rows, ["M"], 100)

	def test_reimport_keeps_adjusted_production_quantities(self):
		old = [("P1", "Navy", "6", 10, 10), ("P1", "Navy", "8", 20, 22)]
		new = [("p1", "navy", "6", 12), ("P1", "Navy", "8", 25), ("P1", "Navy", "10", 5)]
		self.assertEqual(merge_production(old, new), [
			("p1", "navy", "6", 12, 12), ("P1", "Navy", "8", 25, 22), ("P1", "Navy", "10", 5, 5),
		])

	def test_editor_lines_become_rows(self):
		lines = [
			{"po_no": " P1 ", "color_name": "Navy", "quantities": {"6": "10", "8": ""}, "production": {"6": 11, "8": 2}},
			{"po_no": "P2", "color_name": "Navy", "quantities": {"6": "1,000"}, "production": {}},
			{"po_no": "", "color_name": "", "quantities": {}, "production": {}},
		]
		self.assertEqual(lines_to_rows(lines, ["6", "8"]), [
			("P1", "Navy", "6", 10, 11), ("P1", "Navy", "8", 0, 2), ("P2", "Navy", "6", 1000, 1000),
		])
		for bad in ([{"color_name": "Navy", "quantities": {"6": "x"}}], [{"po_no": "P1", "quantities": {"6": 1}}]):
			with self.subTest(bad=bad), self.assertRaises(ValueError):
				lines_to_rows(bad, ["6"])

	def test_order_quantity_manual_or_from_breakdown(self):
		# Manual: typed quantity stays, the difference is spare (negative = short).
		self.assertEqual(order_quantity(True, 8000, 7828, True), (8000, 172))
		self.assertEqual(order_quantity(True, 7800, 7828, True), (7800, -28))
		# Not manual: follows the customer breakdown total.
		self.assertEqual(order_quantity(False, 8000, 7828, True), (7828, 0))
		# No breakdown yet: keep what was typed either way.
		self.assertEqual(order_quantity(False, 500, None, False), (500, 0))
		self.assertEqual(order_quantity(True, None, 0, False), (0, 0))

	def test_size_run_match_prefers_exact_then_smallest_cover(self):
		runs = [("XS-XXL", ["XS", "S", "M", "L", "XL", "XXL"]), ("S-XL", ["S", "M", "L", "XL"]), ("6-24", [str(n) for n in range(6, 25, 2)])]
		self.assertEqual(size_run_match(["M", "L"], runs), "S-XL")
		self.assertEqual(size_run_match(["xs", "S", "M", "L", "XL", "XXL"], runs), "XS-XXL")
		self.assertEqual(size_run_match(["6", "24"], runs), "6-24")
		self.assertIsNone(size_run_match(["26"], runs))

	def test_parse_excel_sheet_like_the_order_matrix(self):
		parsed = parse_breakdown_table(split_pasted_text(SHEET))
		self.assertEqual(parsed["sizes"], ["6", "8", "10", "12", "14", "16", "18", "20", "22", "24"])
		self.assertEqual(parsed["warnings"], [])
		self.assertEqual(len(parsed["rows"]), 80)
		self.assertEqual(parsed["rows"][0], ("HE8445133", "White", "6", 25))
		matrix = breakdown_matrix(parsed["rows"], parsed["sizes"])
		self.assertEqual(matrix["production_total"], 7828)
		self.assertEqual(matrix["total"], 7828)
		self.assertEqual(matrix["size_totals"]["8"], 1047)
		self.assertEqual([line["total"] for line in matrix["lines"]], [519, 3250, 400, 82, 255, 907, 293, 2122])
		self.assertEqual(matrix["lines"][2]["color_name"], "Cobalt Blue")

	def test_parse_warns_when_sheet_totals_disagree(self):
		sheet = SHEET.replace("\t519\n", "\t520\n").replace("\t7828\n", "\t7800\n")
		warnings = parse_breakdown_table(split_pasted_text(sheet))["warnings"]
		self.assertEqual(warnings[0], ("Row {0} ({1} {2}): sheet total {3}, sizes add up to {4}.", 2, "HE8445133", "White", 520, 519))
		self.assertEqual(warnings[1][1:], ("grand total", 7800, 7828))

	def test_parse_handles_xlsx_values_merged_cells_blanks_and_no_po(self):
		table = [
			["Style 123"],
			["Colour", "S", "M", 6.0, "Total"],
			["Navy", 10, None, 2.0, 12],
			["", "", 5, "", 5],
			["Black", "", "", "", ""],
		]
		parsed = parse_breakdown_table(table)
		self.assertEqual(parsed["sizes"], ["S", "M", "6"])
		self.assertEqual(parsed["rows"], [("", "Navy", "S", 10), ("", "Navy", "6", 2), ("", "Navy", "M", 5)])

	def test_parse_rejects_bad_sheets(self):
		for table in (
			[["PO", "6", "8"], ["A", 1, 2]],
			[["颜色", "合计"], ["Navy", 3]],
			[["颜色", "6", "6"], ["Navy", 1, 2]],
			[["颜色", "6"], ["Navy", "x"]],
			[["颜色", "6"], ["Navy", "1.5"]],
			[["颜色", "6"], ["", ""]],
			[["PO号", "颜色", "6"], ["A", "Navy", 1], ["a", "navy", 2]],
		):
			with self.subTest(table=table), self.assertRaises(ValueError):
				parse_breakdown_table(table)

	def test_csv_fallback_and_size_order(self):
		self.assertEqual(split_pasted_text("颜色,6\nNavy,\"1,000\""), [["颜色", "6"], ["Navy", "1,000"]])
		rows = [("", "Navy", "L", 1), ("", "Navy", "S", 1)]
		self.assertEqual(ordered_sizes(rows, ["S", "M", "L"]), ["S", "L"])
		# A selected size run shows all of its sizes as columns.
		self.assertEqual(ordered_sizes(rows, [], ["XS", "S", "L"]), ["XS", "S", "L"])
		self.assertEqual(ordered_sizes(rows + [("", "Navy", "XL", 1)], [], ["S", "L"]), ["S", "L", "XL"])
		self.assertEqual(ordered_sizes(rows), ["L", "S"])

	def test_measurement_accepts_decimal_keyboard_input_and_zero(self):
		self.assertEqual(measurement_value(" 42,25 "), 42.25)
		self.assertEqual(measurement_value("0"), 0)
		for value in ("", "NaN", "Infinity", "-1", "1.12345", "24 cm"):
			with self.subTest(value=value), self.assertRaises(ValueError):
				measurement_value(value)

	def test_append_is_sequential_and_retries_are_idempotent(self):
		points = [{"name": "Chest", "target": 48.5}, {"name": "Length", "target": 60}]
		first = append_sample(points, 12, [], 1, ["48,25", "60"])
		self.assertEqual(first[0], {
			"sample_number": 1, "point_name": "Chest", "target_value": 48.5, "actual_value": 48.25,
		})
		self.assertEqual(append_sample(points, 12, first, 1, ["48.25", "60"]), [])
		second = append_sample(points, 12, first, 2, ["49", "61"])
		self.assertEqual([row["sample_number"] for row in second], [2, 2])
		for number, values in ((1, [49, 60]), (3, [49, 60]), (2, [49])):
			with self.subTest(number=number, values=values), self.assertRaises(ValueError):
				append_sample(points, 12, first, number, values)

	def test_tolerances_accept_asymmetry_zero_and_blank_pairs(self):
		self.assertIsNone(tolerance_limits(" ", None))
		self.assertEqual(tolerance_limits(0, "0,125"), (0, 0.125))
		for limits in (("", "0"), ("-1", "1"), ("0", "0.00001")):
			with self.subTest(limits=limits), self.assertRaises(ValueError):
				tolerance_limits(*limits)

	def test_tolerance_boundaries_and_defects_are_counted_per_size_and_per_piece(self):
		points = [
			{"name": "Chest", "target": 48.5, "tolerance": [0.1, 0.3]},
			{"name": "Length", "target": 60, "tolerance": [0, 0]},
			{"name": "Legacy", "target": 30},
		]
		first = sample_rows(points, 1, ["48.801", "59.9", "50"])
		second = sample_rows(points, 2, ["48.4", "60", "10"])
		third = sample_rows(points, 3, ["48.8", "60", "10"])
		has_tolerance, marks, major_defects, defective_samples = tolerance_summary(points, first + second + third)
		self.assertTrue(has_tolerance)
		self.assertEqual(marks, [("+0.301", "+0.001"), ("-0.1", "-0.1")] + [("", "")] * 7)
		self.assertEqual((major_defects, defective_samples), (2, 1))

	def test_legacy_report_without_tolerances_can_resume_without_grading(self):
		points = [{"name": "Chest", "target": 48.5}]
		rows = append_sample(points, 12, [], 1, [50])
		self.assertEqual(tolerance_summary(points, rows), (False, [("", "")], 0, 0))

	def test_fourth_decimal_is_saved_and_compared_at_inch_tolerance_boundary(self):
		self.assertEqual(tolerance_limits("0.0001", "0,0001"), (0.0001, 0.0001))
		points = [{"name": "Chest", "target": 20.125, "tolerance": [0.0001, 0.0001]}]
		first = append_sample(points, 12, [], 1, ["20.1251"])
		self.assertEqual(first[0]["actual_value"], 20.1251)
		self.assertEqual(append_sample(points, 12, first, 1, ["20,1251"]), [])
		second = append_sample(points, 12, first, 2, ["20.1248"])
		self.assertEqual(tolerance_summary(points, first + second), (
			True, [("", ""), ("-0.0002", "-0.0001")], 1, 1,
		))
