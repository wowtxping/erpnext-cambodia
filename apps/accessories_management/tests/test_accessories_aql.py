import pathlib
import sys
import unittest

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))

from accessories_management.domain.aql import (  # noqa: E402
	compute_aql_plan,
	evaluate_qc_verdict,
	lookup_aql_sample_size,
	tally_defect_rows,
)


class TestAccessoriesAQL(unittest.TestCase):
	def test_aql_sample_size_lookup(self):
		self.assertEqual(lookup_aql_sample_size(0), 0)
		self.assertEqual(lookup_aql_sample_size(50), 8)
		self.assertEqual(lookup_aql_sample_size(500), 50)
		self.assertEqual(lookup_aql_sample_size(1200), 80)
		self.assertEqual(lookup_aql_sample_size(3200), 125)
		self.assertEqual(lookup_aql_sample_size(10000), 200)
		self.assertEqual(lookup_aql_sample_size(1, "II"), 1)
		self.assertEqual(lookup_aql_sample_size(5, "II"), 2)

	def test_compute_aql_25_plan(self):
		plan = compute_aql_plan(1000, inspection_level="II", aql_major=2.5, aql_minor=4.0)
		self.assertEqual(plan["aql_sample_size"], 80)
		self.assertEqual(plan["sample_size"], 80)
		self.assertEqual(plan["ac_major"], 5)
		self.assertEqual(plan["re_major"], 6)
		self.assertEqual(plan["ac_minor"], 7)
		self.assertEqual(plan["re_minor"], 8)

	def test_tally_defect_rows_paired_and_verdict(self):
		rows = [
			{"item_no": 1, "is_child": 0, "category": "Minor", "qty": 2, "defect_qty": 2},
			{"item_no": 1, "is_child": 1, "category": "Major", "qty": 2, "defect_qty": 3},
			{"item_no": 5, "is_child": 0, "category": "Minor", "qty": 1, "defect_qty": 1},
		]
		counts = tally_defect_rows(rows)
		self.assertEqual(counts["Critical"], 0)
		self.assertEqual(counts["Major"], 2)
		self.assertEqual(counts["Minor"], 1)
		self.assertEqual(counts["total_defective_pcs"], 3)
		self.assertEqual(counts["total_defect_points"], 6)
		self.assertEqual(evaluate_qc_verdict(counts, ac_major=5, ac_minor=7), "PASS")
		self.assertEqual(evaluate_qc_verdict(counts, ac_major=1, ac_minor=7), "FAIL")
		self.assertEqual(evaluate_qc_verdict({"Critical": 1, "Major": 0, "Minor": 0}, ac_major=5, ac_minor=7), "FAIL")

	def test_tally_rejects_defect_points_lt_pieces(self):
		with self.assertRaises(ValueError):
			tally_defect_rows([{"item_no": 1, "is_child": 0, "category": "Major", "qty": 3, "defect_qty": 1}])

	def test_independent_defect_groups_must_not_overlap(self):
		first = {"item_no": 1, "category": "Major", "qty": 4}
		second = {"item_no": 2, "category": "Major", "qty": 2}
		with self.assertRaises(ValueError):
			tally_defect_rows([first, second])

		second["item_no"] = 5
		self.assertEqual(tally_defect_rows([second, first])["Major"], 6)


if __name__ == "__main__":
	unittest.main()
