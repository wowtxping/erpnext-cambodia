import pathlib
import sys
import unittest

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))

from completion.domain.workflow import (  # noqa: E402
	DEFAULT_WORK_GROUP,
	DEPARTMENTS,
	DEPT_SUPERVISOR_ROLES,
	MANAGER_ROLE,
	PACKING_DEPARTMENT,
	STAGE_DONE,
	STAGE_DRAFT,
	STAGE_NA,
	STAGE_PENDING,
	STAGE_RETURNED,
	STAGE_SKIPPED,
	STAGE_WAITING,
	STATUS_COMPLETED,
	STATUS_IN_PROGRESS,
	STATUS_PENDING_APPROVAL,
	STATUS_RETURNED,
	VALID_WORK_GROUPS,
	VIEWER_ROLE,
	apply_manager_return,
	build_initial_stages,
	can_approve_or_return,
	can_create_for_department,
	can_edit_department,
	compute_order_summary,
	compute_stage_variances,
	find_previous_completed_stage,
	get_user_departments,
	normalize_packing_quantities,
	promote_next_stage,
	resolve_start_department,
	validate_stage_submission,
)


class TestCompletionWorkflowDomain(unittest.TestCase):
	def test_resolve_start_department(self):
		self.assertEqual(resolve_start_department("织到落"), "织机")
		self.assertEqual(resolve_start_department("缝到落"), "缝挑")
		self.assertEqual(resolve_start_department("洗到落"), "洗水")
		self.assertEqual(resolve_start_department("车到包"), "车唛")
		self.assertEqual(resolve_start_department("查片开始"), "查片")
		self.assertEqual(resolve_start_department("查补开始"), "查补")
		self.assertEqual(resolve_start_department("烫衣到包"), "烫衣")
		self.assertEqual(resolve_start_department("包装"), "包装")
		self.assertEqual(resolve_start_department(""), "织机")
		self.assertEqual(resolve_start_department(None), "织机")

	def test_build_initial_stages(self):
		self.assertEqual(DEPARTMENTS, ("织机", "查片", "缝挑", "洗水", "车唛", "烫衣", "查补", "包装"))
		self.assertEqual(len(VALID_WORK_GROUPS), 45)
		self.assertIn("YX", VALID_WORK_GROUPS)
		self.assertIn("YF", VALID_WORK_GROUPS)
		self.assertIn("DFHD", VALID_WORK_GROUPS)
		self.assertIn("ZCZ", VALID_WORK_GROUPS)
		self.assertEqual(DEFAULT_WORK_GROUP, "A")

		stages = build_initial_stages("缝挑")
		self.assertEqual(len(stages), 8)
		self.assertEqual([r["department"] for r in stages], list(DEPARTMENTS))
		self.assertEqual(stages[0]["stage_status"], STAGE_NA)
		self.assertEqual(stages[0]["work_group"], "")
		self.assertEqual(stages[1]["stage_status"], STAGE_NA)
		self.assertEqual(stages[2]["stage_status"], STAGE_DRAFT)
		self.assertEqual(stages[2]["work_group"], "A")
		for idx in range(3, 8):
			self.assertEqual(stages[idx]["stage_status"], STAGE_WAITING)
			self.assertEqual(stages[idx]["work_group"], "A")

	def test_role_permissions(self):
		linking_roles = [DEPT_SUPERVISOR_ROLES["缝挑"], "Desk User"]
		self.assertEqual(get_user_departments(linking_roles), ["缝挑"])
		self.assertTrue(can_create_for_department(linking_roles, "缝挑"))
		self.assertFalse(can_create_for_department(linking_roles, "织机"))
		self.assertTrue(can_edit_department(linking_roles, "缝挑"))
		self.assertFalse(can_edit_department(linking_roles, "洗水"))
		self.assertFalse(can_approve_or_return(linking_roles))

		mgr_roles = [MANAGER_ROLE]
		self.assertTrue(can_approve_or_return(mgr_roles))
		self.assertFalse(can_create_for_department(mgr_roles, "织机"))

		viewer_roles = [VIEWER_ROLE]
		self.assertEqual(get_user_departments(viewer_roles), [])
		self.assertFalse(can_approve_or_return(viewer_roles))

		admin_roles = ["System Manager"]
		self.assertEqual(get_user_departments(admin_roles), list(DEPARTMENTS))
		self.assertTrue(can_create_for_department(admin_roles, "洗水"))
		self.assertTrue(can_approve_or_return(admin_roles))

	def test_dual_variance_and_skip_resolution(self):
		stages = build_initial_stages("缝挑")
		stages[2]["stage_status"] = STAGE_DONE
		stages[2]["completed_qty"] = 980
		stages[3]["stage_status"] = STAGE_SKIPPED
		stages[3]["is_skipped"] = 1

		prev_for_wash = find_previous_completed_stage(stages, 3)
		self.assertIsNotNone(prev_for_wash)
		self.assertEqual(prev_for_wash["department"], "缝挑")

		# Label (index 4) skips past Skipped Washing back to Done Linking (980)
		prev_for_label = find_previous_completed_stage(stages, 4)
		self.assertIsNotNone(prev_for_label)
		self.assertEqual(prev_for_label["department"], "缝挑")

		var_short = compute_stage_variances(970, 1000, prev_for_label)
		self.assertEqual(var_short["order_variance"], -30)
		self.assertEqual(var_short["variance_status"], "少产")
		self.assertEqual(var_short["has_prev_dept"], 1)
		self.assertEqual(var_short["prev_department"], "缝挑")
		self.assertEqual(var_short["prev_completed_qty"], 980)
		self.assertEqual(var_short["prev_variance"], -10)

		var_surplus = compute_stage_variances(1010, 1000, prev_for_label)
		self.assertEqual(var_surplus["order_variance"], 10)
		self.assertEqual(var_surplus["variance_status"], "超产")
		self.assertEqual(var_surplus["prev_variance"], 30)

	def test_validate_stage_submission_rules(self):
		with self.assertRaises(ValueError):
			validate_stage_submission({"is_skipped": 0}, 1000, None)

		with self.assertRaises(ValueError):
			validate_stage_submission(
				{
					"signature_url": "/files/sig.jpg",
					"is_skipped": 0,
					"work_group": "A",
					"completion_date": "2026-11-24",
					"completed_qty": 950,
					"variance_reason": "",
				},
				1000,
				None,
			)

		res_short = validate_stage_submission(
			{
				"signature_url": "/files/sig.jpg",
				"is_skipped": 0,
				"work_group": "12",
				"completion_date": "2026-11-24",
				"completed_qty": 950,
				"variance_reason": "织片损耗 50 件",
			},
			1000,
			None,
		)
		self.assertEqual(res_short["stage_status"], STAGE_DONE)
		self.assertEqual(res_short["order_variance"], -50)
		self.assertEqual(res_short["variance_status"], "少产")

		prev_stage = {"department": "缝挑", "completed_qty": 980}
		res_flat = validate_stage_submission(
			{
				"signature_url": "/files/sig.jpg",
				"is_skipped": 0,
				"work_group": "A",
				"completion_date": "2026-11-24",
				"completed_qty": 980,
				"variance_reason": "",
			},
			1000,
			prev_stage,
		)
		self.assertEqual(res_flat["prev_variance"], 0)
		self.assertEqual(res_flat["variance_reason"], "")

		res_zero = validate_stage_submission(
			{
				"signature_url": "/files/sig.jpg",
				"is_skipped": 0,
				"work_group": "A",
				"completion_date": "2026-11-24",
				"completed_qty": 0,
				"variance_reason": "",
			},
			1000,
			{"department": "缝挑", "completed_qty": 0},
		)
		self.assertEqual(res_zero["prev_variance"], 0)
		self.assertEqual(res_zero["variance_reason"], "")

		with self.assertRaises(ValueError):
			validate_stage_submission(
				{
					"signature_url": "/files/sig.jpg",
					"is_skipped": 0,
					"work_group": "A",
					"completion_date": "2026-11-24",
					"completed_qty": 1100,
					"variance_reason": "",
				},
				1000,
				{"department": "缝挑", "completed_qty": 1200},
			)

		with self.assertRaises(ValueError):
			validate_stage_submission(
				{
					"signature_url": "/files/sig.jpg",
					"is_skipped": 0,
					"work_group": "A",
					"completion_date": "2026-11-24",
					"completed_qty": 970,
					"variance_reason": "",
				},
				1000,
				prev_stage,
			)

		with self.assertRaises(ValueError):
			validate_stage_submission(
				{"signature_url": "/files/sig.jpg", "is_skipped": 1, "skip_reason": ""},
				1000,
				None,
			)

		res_skip = validate_stage_submission(
			{"signature_url": "/files/sig.jpg", "is_skipped": 1, "skip_reason": "本款免洗水"},
			1000,
			None,
		)
		self.assertEqual(res_skip["stage_status"], STAGE_SKIPPED)
		self.assertEqual(res_skip["is_skipped"], 1)
		self.assertEqual(res_skip["work_group"], "")
		self.assertIsNone(res_skip["completed_qty"])

	def test_packing_shipped_and_stock_quantities(self):
		self.assertEqual(PACKING_DEPARTMENT, "包装")
		self.assertEqual(normalize_packing_quantities(1000), {"shipped_qty": None, "stock_qty": None})
		self.assertEqual(
			normalize_packing_quantities(1000, 700, 250),
			{"shipped_qty": 700, "stock_qty": 250},
		)
		self.assertEqual(
			normalize_packing_quantities(1000, "700", ""),
			{"shipped_qty": 700, "stock_qty": None},
		)
		with self.assertRaises(ValueError):
			normalize_packing_quantities(1000, 700, 400)
		with self.assertRaises(ValueError):
			normalize_packing_quantities(1000, -1, 0)
		with self.assertRaises(ValueError):
			normalize_packing_quantities(1000, "7.5", 0)
		with self.assertRaises(ValueError):
			normalize_packing_quantities(None, 700, 200)

		base = {
			"signature_url": "/files/sig.jpg",
			"is_skipped": 0,
			"work_group": "A",
			"completion_date": "2026-11-30",
			"completed_qty": 1000,
			"variance_reason": "",
		}
		res = validate_stage_submission(
			{**base, "shipped_qty": 800, "stock_qty": 150},
			1000,
			None,
			PACKING_DEPARTMENT,
		)
		self.assertEqual(res["shipped_qty"], 800)
		self.assertEqual(res["stock_qty"], 150)

		res_other = validate_stage_submission(
			{**base, "shipped_qty": 800, "stock_qty": 150},
			1000,
			None,
			"缝挑",
		)
		self.assertIsNone(res_other["shipped_qty"])
		self.assertIsNone(res_other["stock_qty"])

		res_skip = validate_stage_submission(
			{
				"signature_url": "/files/sig.jpg",
				"is_skipped": 1,
				"skip_reason": "客户取消包装",
				"shipped_qty": 10,
				"stock_qty": 10,
			},
			1000,
			None,
			PACKING_DEPARTMENT,
		)
		self.assertIsNone(res_skip["shipped_qty"])
		self.assertIsNone(res_skip["stock_qty"])

	def test_progression_summary_and_manager_return(self):
		stages = build_initial_stages("缝挑")
		s0 = compute_order_summary(stages, approved=False)
		self.assertEqual(s0["progress_label"], "缝挑-草稿")
		self.assertEqual(s0["overall_status"], STATUS_IN_PROGRESS)
		self.assertEqual(s0["applicable_stages_count"], 6)
		self.assertEqual(s0["completed_stages_count"], 0)

		# Complete Linking (index 2) -> Washing becomes 未完工
		stages[2].update(
			{
				"stage_status": STAGE_DONE,
				"completed_qty": 1000,
				"order_variance": 0,
				"completion_date": "2026-11-24",
				"supervisor_signature": "/files/s2.jpg",
			}
		)
		promote_next_stage(stages, 2)
		s1 = compute_order_summary(stages, approved=False)
		self.assertEqual(stages[3]["stage_status"], STAGE_PENDING)
		self.assertEqual(s1["progress_label"], "洗水-未完工")
		self.assertEqual(s1["last_completed_department"], "缝挑")
		self.assertEqual(s1["last_completed_qty"], 1000)

		# Complete/skip remaining stages through Packing (index 7)
		for idx in range(3, 8):
			stages[idx].update(
				{
					"stage_status": STAGE_SKIPPED if idx == 3 else STAGE_DONE,
					"is_skipped": 1 if idx == 3 else 0,
					"completed_qty": None if idx == 3 else 1005,
					"order_variance": None if idx == 3 else 5,
					"completion_date": None if idx == 3 else "2026-11-24",
					"supervisor_signature": f"/files/s{idx}.jpg",
				}
			)
		s_wait_mgr = compute_order_summary(stages, approved=False)
		self.assertEqual(s_wait_mgr["overall_status"], STATUS_PENDING_APPROVAL)
		self.assertEqual(s_wait_mgr["progress_label"], "待经理审批")
		self.assertEqual(s_wait_mgr["completed_stages_count"], 6)

		# Manager returns to 烫衣 (index 5); later departments keep their signatures
		returned = apply_manager_return(stages, "烫衣")
		self.assertEqual(returned[5]["stage_status"], STAGE_RETURNED)
		self.assertEqual(returned[5]["supervisor_signature"], "")
		self.assertEqual(returned[5]["completed_qty"], 1005)
		self.assertEqual(returned[:5], stages[:5])
		self.assertEqual(returned[6:], stages[6:])
		self.assertEqual(stages[5]["stage_status"], STAGE_DONE)

		s_ret = compute_order_summary(returned, approved=False)
		self.assertEqual(s_ret["overall_status"], STATUS_RETURNED)
		self.assertEqual(s_ret["progress_label"], "烫衣-已退回")
		self.assertEqual(s_ret["completed_stages_count"], 5)

		with self.assertRaisesRegex(ValueError, "请先等已退回部门重新提交"):
			apply_manager_return(returned, "车唛")

		returned[5].update(stage_status=STAGE_DONE, completed_qty=1003, supervisor_signature="/files/revised.jpg")
		self.assertEqual(compute_order_summary(returned)["overall_status"], STATUS_PENDING_APPROVAL)
		prev = find_previous_completed_stage(returned, 6)
		self.assertIsNotNone(prev)
		assert prev is not None
		self.assertEqual(prev["department"], "烫衣")
		self.assertEqual(compute_stage_variances(returned[6]["completed_qty"], 1000, prev)["prev_variance"], 2)

		returned[5].update(stage_status=STAGE_SKIPPED, is_skipped=1, completed_qty=None)
		prev = find_previous_completed_stage(returned, 6)
		self.assertIsNotNone(prev)
		assert prev is not None
		self.assertEqual(prev["department"], "车唛")
		self.assertEqual(compute_stage_variances(returned[6]["completed_qty"], 1000, prev)["prev_variance"], 0)

		s_done = compute_order_summary(stages, approved=True)
		self.assertEqual(s_done["overall_status"], STATUS_COMPLETED)
		self.assertEqual(s_done["progress_label"], "已完成")


if __name__ == "__main__":
	unittest.main()
