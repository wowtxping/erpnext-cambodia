import pathlib
import sys
import unittest

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))

from accessories_management.domain.workflow import (  # noqa: E402
	can_putaway_record,
	can_qa,
	compute_receipt_variance,
	compute_stock_balance,
	derive_lifecycle_status,
	derive_style_lifecycle_status,
	evaluate_style_arrival_completeness,
	is_defective_cabinet_location,
	is_style_kit_complete,
	po_requires_label_stage,
	validate_defective_entry,
	validate_issue_qty,
	validate_return_qty,
)


class TestAccessoriesWorkflow(unittest.TestCase):
	def test_receipt_variance(self):
		self.assertEqual(compute_receipt_variance(500, 0), {"variance_qty": -500, "variance_status": "未到货"})
		self.assertEqual(compute_receipt_variance(500, 500), {"variance_qty": 0, "variance_status": "齐数"})
		self.assertEqual(compute_receipt_variance(500, 480), {"variance_qty": -20, "variance_status": "短缺"})
		self.assertEqual(compute_receipt_variance(500, 520), {"variance_qty": 20, "variance_status": "超收"})
		with self.assertRaises(ValueError):
			compute_receipt_variance(-1, 10)

	def test_putaway_gates(self):
		ok, _ = can_putaway_record(100, "合格", "已确认", 0)
		self.assertTrue(ok)
		ok_conc, _ = can_putaway_record(100, "特采放行", "已确认", 0)
		self.assertTrue(ok_conc)

		self.assertFalse(can_putaway_record(0, "合格", "已确认", 0)[0])
		self.assertFalse(can_putaway_record(100, "待检验", "已确认", 0)[0])
		self.assertFalse(can_putaway_record(100, "不合格", "已确认", 0)[0])
		self.assertFalse(can_putaway_record(100, "合格", "待QA确认", 0)[0])
		self.assertFalse(can_putaway_record(100, "合格", "已确认", 1)[0])

	def test_stock_issue_return_lifecycle(self):
		self.assertEqual(compute_stock_balance(500, 300, 20), 220)
		self.assertEqual(validate_issue_qty(200, 500), 200)
		with self.assertRaises(ValueError):
			validate_issue_qty(0, 500)
		with self.assertRaises(ValueError):
			validate_issue_qty(600, 500)

		self.assertEqual(validate_return_qty(0, 200, 0), 0)
		self.assertEqual(validate_return_qty(50, 200, 100), 50)
		with self.assertRaises(ValueError):
			validate_return_qty(150, 200, 100)

		self.assertEqual(derive_lifecycle_status(0, "未到货", "未制卡", 0, 0, 0, 0), "未到货")
		self.assertEqual(derive_lifecycle_status(500, "待检验", "未制卡", 0, 0, 0, 0), "待质检")
		self.assertEqual(derive_lifecycle_status(500, "合格", "未制卡", 0, 0, 0, 0), "待制卡")
		self.assertEqual(derive_lifecycle_status(500, "合格", "已确认", 0, 0, 0, 0), "待入库")
		self.assertEqual(derive_lifecycle_status(500, "合格", "已确认", 1, 0, 0, 0), "在库")
		self.assertEqual(derive_lifecycle_status(500, "合格", "已确认", 1, 200, 0, 0), "部分出库")
		self.assertEqual(derive_lifecycle_status(500, "合格", "已确认", 1, 500, 0, 0), "已出库")
		self.assertEqual(derive_lifecycle_status(500, "合格", "已确认", 1, 500, 0, 1), "已退回结案")

	def test_kit_completeness_and_label_stage(self):
		rows = [
			{"received_qty": 500, "qc_status": "合格", "trim_card_status": "已确认"},
			{"received_qty": 0, "qc_status": "未到货", "trim_card_status": "未制卡"},
		]
		self.assertFalse(is_style_kit_complete(rows, manual_kit_complete=False))
		self.assertTrue(is_style_kit_complete(rows, manual_kit_complete=True))
		rows[1] = {"received_qty": 500, "qc_status": "特采放行", "trim_card_status": "已确认"}
		self.assertTrue(is_style_kit_complete(rows, manual_kit_complete=False))

		self.assertTrue(po_requires_label_stage("织到落"))
		self.assertTrue(po_requires_label_stage("缝到落"))
		self.assertTrue(po_requires_label_stage("车到包"))
		self.assertFalse(po_requires_label_stage("烫到包"))
		self.assertFalse(po_requires_label_stage("包装"))

	def test_defective_entry_validation(self):
		self.assertTrue(is_defective_cabinet_location("不合格辅料柜"))
		self.assertFalse(is_defective_cabinet_location("A-01-01"))
		self.assertEqual(
			validate_defective_entry(5),
			{"defective_qty": 5, "storage_location": "不合格辅料柜"},
		)
		with self.assertRaises(ValueError):
			validate_defective_entry(0)
		with self.assertRaises(ValueError):
			validate_defective_entry(-2)
		with self.assertRaises(ValueError):
			validate_defective_entry(3, "A-01-01")

	def test_style_arrival_completeness_strict_rules(self):
		# Equal to order_qty is NOT complete (> order_qty required)
		rows = [
			{"accessory_type": "主唛", "received_qty": 1000, "is_closed": 0},
			{"accessory_type": "吊牌", "received_qty": 1050, "is_closed": 0},
		]
		res_eq = evaluate_style_arrival_completeness(rows, 1000, manual_confirmed=True)
		self.assertFalse(res_eq["all_types_exceed_order"])
		self.assertFalse(res_eq["is_arrived_complete"])
		self.assertEqual(res_eq["arrival_label"], "未齐")
		self.assertFalse(res_eq["by_type"]["主唛"]["item_arrived_complete"])
		self.assertTrue(res_eq["by_type"]["吊牌"]["item_arrived_complete"])

		# Multi-batch sum > order_qty meets condition 1, still needs manual_confirmed=True
		rows.append({"accessory_type": "主唛", "received_qty": 50, "is_closed": 0})
		res_no_manual = evaluate_style_arrival_completeness(rows, 1000, manual_confirmed=False)
		self.assertTrue(res_no_manual["all_types_exceed_order"])
		self.assertFalse(res_no_manual["is_arrived_complete"])
		self.assertEqual(res_no_manual["arrival_label"], "未齐")

		res_ok = evaluate_style_arrival_completeness(rows, 1000, manual_confirmed=True)
		self.assertTrue(res_ok["all_types_exceed_order"])
		self.assertTrue(res_ok["is_arrived_complete"])
		self.assertEqual(res_ok["arrival_label"], "已来齐")

		# Zero order_qty cannot be marked complete
		res_zero = evaluate_style_arrival_completeness(rows, 0, manual_confirmed=True)
		self.assertFalse(res_zero["is_arrived_complete"])

	def test_derive_style_lifecycle_status(self):
		self.assertEqual(
			derive_style_lifecycle_status([
				{"received_qty": 500, "qc_status": "合格", "trim_card_status": "已确认", "is_stocked": 1, "issued_qty": 0, "returned_qty": 0, "is_closed": 0},
				{"received_qty": 500, "qc_status": "待检验", "trim_card_status": "未制卡", "is_stocked": 0, "issued_qty": 0, "returned_qty": 0, "is_closed": 0},
			]),
			"质检中",
		)
		self.assertEqual(
			derive_style_lifecycle_status([
				{"received_qty": 500, "qc_status": "合格", "trim_card_status": "已确认", "is_stocked": 1, "issued_qty": 0, "returned_qty": 0, "is_closed": 0},
			]),
			"在库",
		)

	def test_can_qa_matches_doctype_permissions(self):
		self.assertFalse(can_qa(["Quality Manager"]))
		self.assertTrue(can_qa(["Accessories QA"]))
		self.assertTrue(can_qa(["Accessories Warehouse Supervisor"]))
		self.assertTrue(can_qa(["System Manager"]))


if __name__ == "__main__":
	unittest.main()
