import pathlib
import sys
import unittest

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))

from yarn_management.domain.aql import (  # noqa: E402
	compute_yarn_aql_plan,
	evaluate_overall_yarn_verdict,
	tally_defect_rows,
)
from yarn_management.domain.workflow import (  # noqa: E402
	can_putaway_yarn,
	compute_yarn_receipt_variance,
	compute_yarn_stock_balance,
	derive_yarn_lifecycle_status,
	detect_multi_dye_lots,
	is_po_yarn_complete,
	validate_yarn_issue,
	validate_yarn_return,
)


class TestYarnAqlWorkflow(unittest.TestCase):
	def test_aql_25_bags_and_proportional_weight(self):
		# 500 bags -> code letter H -> sample 50 bags; 10000 kg -> 50/500*10000 = 1000.0 kg
		plan = compute_yarn_aql_plan(500, 10000.0, inspection_level="II")
		self.assertEqual(plan["aql_sample_bags"], 50)
		self.assertEqual(plan["aql_sample_weight_kg"], 1000.0)
		self.assertEqual(plan["ac_major"], 3)
		self.assertEqual(plan["re_major"], 4)

		counts = tally_defect_rows([{"item_no": 1, "is_child": 0, "category": "Major", "qty": 1, "defect_qty": 2}])
		self.assertEqual(evaluate_overall_yarn_verdict(counts, 3, 5, ["PASS", "PASS", "PASS", "PASS"]), "PASS")
		self.assertEqual(evaluate_overall_yarn_verdict(counts, 3, 5, ["PASS", "FAIL", "PASS", "PASS"]), "FAIL")

	def test_receipt_variance_putaway_and_multi_dye_lots(self):
		self.assertEqual(
			compute_yarn_receipt_variance(10, 250.0, 9, 224.5),
			{"bags_variance": -1, "weight_variance_kg": -25.5, "variance_status": "短重"},
		)
		self.assertFalse(can_putaway_yarn(224.5, "待检验", 0)[0])
		self.assertFalse(can_putaway_yarn(0.0, "合格", 0)[0])
		self.assertTrue(can_putaway_yarn(224.5, "合格", 0)[0])
		self.assertTrue(can_putaway_yarn(224.5, "特采放行", 0)[0])

		multi = detect_multi_dye_lots([
			{"production_order": "PO-1", "color_name": "Navy", "dye_lot": "L1", "is_closed": 0},
			{"production_order": "PO-1", "color_name": "Navy", "dye_lot": "L2", "is_closed": 0},
			{"production_order": "PO-1", "color_name": "Black", "dye_lot": "B1", "is_closed": 0},
		])
		self.assertEqual(multi, {("PO-1", "Navy")})

	def test_weight_only_stock_moves_cannot_invent_bags(self):
		self.assertEqual(validate_yarn_issue(5, 20, 0, 0), {"issue_weight_kg": 5.0, "issue_bags": 0})
		with self.assertRaises(ValueError):
			validate_yarn_issue(5, 20, 1, 0)

		self.assertEqual(validate_yarn_return(5, 20, 10, 0, 1, 1), {"return_weight_kg": 5.0, "return_bags": 0})
		with self.assertRaises(ValueError):
			validate_yarn_return(5, 20, 10, 1, 1, 1)

	def test_issue_return_zero_and_lifecycle(self):
		bal = compute_yarn_stock_balance(10, 4, 1, 250.0, 100.0, 20.5)
		self.assertEqual(bal, {"current_stock_bags": 7, "current_stock_weight_kg": 170.5})
		self.assertEqual(validate_yarn_issue(100.0, 170.5, 4, 7)["issue_weight_kg"], 100.0)
		with self.assertRaises(ValueError):
			validate_yarn_issue(200.0, 170.5, 4, 7)

		# 0 kg return allowed
		self.assertEqual(validate_yarn_return(0.0, 100.0, 0.0, 0, 4, 0), {"return_weight_kg": 0.0, "return_bags": 0})
		with self.assertRaises(ValueError):
			validate_yarn_return(120.0, 100.0, 0.0)

		self.assertEqual(derive_yarn_lifecycle_status(250.0, "合格", 0, 0.0, 0.0, 0), "待入库")
		self.assertEqual(derive_yarn_lifecycle_status(250.0, "合格", 1, 100.0, 0.0, 0), "部分出库")
		self.assertEqual(derive_yarn_lifecycle_status(250.0, "合格", 1, 250.0, 0.0, 1), "已退回结案")
		self.assertTrue(is_po_yarn_complete([{"received_weight_kg": 100.0, "qc_status": "合格"}]))
		self.assertFalse(is_po_yarn_complete([{"received_weight_kg": 100.0, "qc_status": "待检验"}]))

	def test_independent_defect_groups_must_not_overlap(self):
		first = {"item_no": 1, "category": "Major", "qty": 4}
		second = {"item_no": 2, "category": "Major", "qty": 2}
		with self.assertRaises(ValueError):
			tally_defect_rows([first, second])

		second["item_no"] = 5
		self.assertEqual(tally_defect_rows([second, first])["Major"], 6)

	def test_unfinished_lab_results_cannot_pass(self):
		for results in ([], ["PASS", "PASS", "PASS", ""], ["PASS", "PASS"]):
			self.assertEqual(evaluate_overall_yarn_verdict({}, 3, 5, results), "")


if __name__ == "__main__":
	unittest.main()
