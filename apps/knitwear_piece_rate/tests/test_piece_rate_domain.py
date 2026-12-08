"""Offline unit tests for Phase 1 piece-rate domain rules."""

from __future__ import annotations

from datetime import date
from pathlib import Path
import sys
import unittest

APP_ROOT = Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))

from knitwear_piece_rate.domain.pricing import (  # noqa: E402
	COST_ROLE,
	DomainPermissionError,
	DomainValidationError,
	LINKING_RATE_UOM,
	MANAGER_ROLE,
	STATE_APPROVED,
	STATE_DRAFT,
	STATE_REJECTED,
	STATE_SUBMITTED,
	WORK_GROUPS,
	allowed_processes_for_roles,
	can_read_all_processes,
	can_view_rate_approval,
	compute_estimated_fee,
	compute_linking_total_price,
	default_linking_rows,
	default_tiaozhuang_rows,
	duplicate_rate_key,
	normalize_approval_work_groups,
	normalize_linking_premium,
	select_effective_rate,
	validate_linking_subitems,
	validate_rate_approval_fields,
	validate_workflow_transition,
	work_group_rows_for_process,
)


def _sample_approval(**overrides):
	base = {
		"name": "PRA-2026-00001",
		"production_order": "PR26-0001",
		"factory": "EXAMPLE",
		"customer": "Buyer A",
		"style_no": "ST-1001",
		"stage_process": "织机",
		"work_mode": "A",
		"supplier": "",
		"rate_uom": "件",
		"currency": "USD",
		"unit_price": 0.45,
		"ie_minutes": 6.5,
		"effective_date": date(2026, 11, 19),
		"remarks": "初版核价",
		"owner": "sup_knit@example.com",
		"submitted_by": "sup_knit@example.com",
		"front_photo": "/files/sample_front.jpg",
		"back_photo": "/files/sample_back.jpg",
		"supervisor_signature": "data:image/png;base64,SUP",
		"manager_signature": "",
		"workflow_state": STATE_DRAFT,
		"docstatus": 0,
		"version_no": None,
	}
	base.update(overrides)
	return base


class PieceRateDomainTests(unittest.TestCase):
	def test_department_role_mapping(self):
		self.assertEqual(allowed_processes_for_roles(["Piece Rate Knitting Supervisor"]), {"织机"})
		self.assertEqual(allowed_processes_for_roles(["Piece Rate Linking Supervisor"]), {"缝盘"})
		self.assertEqual(allowed_processes_for_roles(["Piece Rate Finishing Supervisor"]), {"后整"})
		self.assertEqual(allowed_processes_for_roles(["System Manager"]), {"织机", "缝盘", "后整"})
		self.assertTrue(can_read_all_processes([MANAGER_ROLE]))
		self.assertTrue(can_read_all_processes([COST_ROLE]))
		self.assertFalse(can_read_all_processes(["Piece Rate Linking Supervisor"]))

	def test_submitter_only_visibility_for_supervisors_vs_admin_and_manager(self):
		doc_a = _sample_approval(
			stage_process="缝盘",
			owner="sup_link_a@example.com",
			submitted_by="sup_link_a@example.com",
			workflow_state=STATE_SUBMITTED,
			docstatus=0,
		)
		doc_a_approved = {**doc_a, "workflow_state": STATE_APPROVED, "docstatus": 1}

		# Own supervisor sees it
		self.assertTrue(can_view_rate_approval("sup_link_a@example.com", ["Piece Rate Linking Supervisor"], doc_a))
		# Another supervisor who has NOT submitted this style cannot see it
		self.assertFalse(can_view_rate_approval("sup_link_b@example.com", ["Piece Rate Linking Supervisor"], doc_a))
		self.assertFalse(can_view_rate_approval("sup_link_b@example.com", ["Piece Rate Linking Supervisor"], doc_a_approved))
		# Once sup_link_b ALSO submits the same (style_no, stage_process), both can see submitted/approved approvals for comparison (but never drafts or other processes)
		self.assertTrue(
			can_view_rate_approval(
				"sup_link_b@example.com",
				["Piece Rate Linking Supervisor"],
				doc_a,
				shared_style_processes={("ST-1001", "缝盘")},
			)
		)
		self.assertTrue(
			can_view_rate_approval(
				"sup_link_b@example.com",
				["Piece Rate Linking Supervisor"],
				doc_a_approved,
				shared_style_processes={("ST-1001", "缝盘")},
			)
		)
		self.assertFalse(
			can_view_rate_approval(
				"sup_link_b@example.com",
				["Piece Rate Linking Supervisor"],
				doc_a,
				shared_style_processes={("ST-1001", "织机")},
			)
		)
		doc_a_draft = {**doc_a, "workflow_state": STATE_DRAFT, "docstatus": 0}
		self.assertFalse(
			can_view_rate_approval(
				"sup_link_b@example.com",
				["Piece Rate Linking Supervisor"],
				doc_a_draft,
				shared_style_processes={("ST-1001", "缝盘")},
			)
		)
		# Other department supervisor cannot see it
		self.assertFalse(can_view_rate_approval("sup_knit@example.com", ["Piece Rate Knitting Supervisor"], doc_a))
		# Admin and Manager see everything
		self.assertTrue(can_view_rate_approval("Administrator", [], doc_a))
		self.assertTrue(can_view_rate_approval("sys@example.com", ["System Manager"], doc_a))
		self.assertTrue(can_view_rate_approval("mgr@example.com", [MANAGER_ROLE], doc_a))
		# Cost user only sees approved rates, not pending/draft
		self.assertFalse(can_view_rate_approval("cost@example.com", [COST_ROLE], doc_a))
		self.assertTrue(can_view_rate_approval("cost@example.com", [COST_ROLE], doc_a_approved))

	def test_field_validations_for_work_mode_uom_currency_and_price(self):
		validate_rate_approval_fields(_sample_approval())
		validate_rate_approval_fields(_sample_approval(work_mode="S", rate_uom="片"))
		validate_rate_approval_fields(_sample_approval(ie_minutes=None))
		with self.assertRaisesRegex(DomainValidationError, "IE时间"):
			validate_rate_approval_fields(_sample_approval(ie_minutes=-1))
		validate_rate_approval_fields(_sample_approval(work_mode="20", rate_uom="道"))

		# Invalid group rejected
		with self.assertRaises(DomainValidationError):
			validate_rate_approval_fields(_sample_approval(work_mode="内做"))
		with self.assertRaises(DomainValidationError):
			validate_rate_approval_fields(_sample_approval(work_mode="5"))
		with self.assertRaises(DomainValidationError):
			validate_rate_approval_fields(_sample_approval(work_mode="7"))

		# Pilot only supports USD
		with self.assertRaises(DomainValidationError):
			validate_rate_approval_fields(_sample_approval(currency="CNY"))

		# Invalid UOM rejected
		with self.assertRaises(DomainValidationError):
			validate_rate_approval_fields(_sample_approval(rate_uom="PCS"))

		# Zero or empty price is allowed (temporary rule); negative is not
		for ok_price in (0, None):
			validate_rate_approval_fields(_sample_approval(unit_price=ok_price))
		with self.assertRaises(DomainValidationError):
			validate_rate_approval_fields(_sample_approval(unit_price=-0.1))

	def test_supervisor_cross_department_and_manager_restrictions(self):
		finishing_doc = _sample_approval(stage_process="后整")
		# Knitting supervisor cannot create or submit finishing rate
		with self.assertRaises(DomainPermissionError):
			validate_workflow_transition(
				user="sup_knit@example.com",
				roles=["Piece Rate Knitting Supervisor"],
				prev_state=None,
				next_state=STATE_DRAFT,
				prev_doc=None,
				curr_doc=finishing_doc,
			)

		# Manager cannot create a supervisor draft
		with self.assertRaises(DomainPermissionError):
			validate_workflow_transition(
				user="mgr@example.com",
				roles=[MANAGER_ROLE],
				prev_state=None,
				next_state=STATE_DRAFT,
				prev_doc=None,
				curr_doc=_sample_approval(),
			)

		# Supervisor cannot submit without front/back sample photos or signature
		for missing_photo_field in ("front_photo", "back_photo"):
			draft_no_photo = _sample_approval(workflow_state=STATE_DRAFT, **{missing_photo_field: ""})
			with self.assertRaises(DomainValidationError):
				validate_workflow_transition(
					user="sup_knit@example.com",
					roles=["Piece Rate Knitting Supervisor"],
					prev_state=STATE_DRAFT,
					next_state=STATE_SUBMITTED,
					prev_doc=draft_no_photo,
					curr_doc={**draft_no_photo, "workflow_state": STATE_SUBMITTED},
				)

		# IE time (standard minutes per piece) is required and > 0 at 送审, for every process
		for proc, roles in (
			("织机", ["Piece Rate Knitting Supervisor"]),
			("后整", ["Piece Rate Finishing Supervisor"]),
		):
			for missing_ie in (None, "", 0):
				draft_no_ie = _sample_approval(
					workflow_state=STATE_DRAFT, stage_process=proc, ie_minutes=missing_ie
				)
				with self.assertRaisesRegex(DomainValidationError, "IE时间"):
					validate_workflow_transition(
						user="sup_knit@example.com",
						roles=roles,
						prev_state=STATE_DRAFT,
						next_state=STATE_SUBMITTED,
						prev_doc=draft_no_ie,
						curr_doc={**draft_no_ie, "workflow_state": STATE_SUBMITTED},
					)
		# ...but a draft may still be saved without it
		draft_no_ie = _sample_approval(workflow_state=STATE_DRAFT, ie_minutes=None)
		validate_workflow_transition(
			user="sup_knit@example.com",
			roles=["Piece Rate Knitting Supervisor"],
			prev_state=STATE_DRAFT,
			next_state=STATE_DRAFT,
			prev_doc=draft_no_ie,
			curr_doc=draft_no_ie,
		)

		draft = _sample_approval(workflow_state=STATE_DRAFT, supervisor_signature="")
		with self.assertRaises(DomainValidationError):
			validate_workflow_transition(
				user="sup_knit@example.com",
				roles=["Piece Rate Knitting Supervisor"],
				prev_state=STATE_DRAFT,
				next_state=STATE_SUBMITTED,
				prev_doc=draft,
				curr_doc={**draft, "workflow_state": STATE_SUBMITTED},
			)

		# Manager can self-approve own/submitted doc for testing when signed (still requires manager_signature)
		pending = _sample_approval(
			workflow_state=STATE_SUBMITTED,
			owner="mgr@example.com",
			submitted_by="mgr@example.com",
			manager_signature="data:image/png;base64,MGR",
		)
		validate_workflow_transition(
			user="mgr@example.com",
			roles=[MANAGER_ROLE],
			prev_state=STATE_SUBMITTED,
			next_state=STATE_APPROVED,
			prev_doc=pending,
			curr_doc={**pending, "workflow_state": STATE_APPROVED},
		)

	def test_manager_cannot_edit_submitted_price_and_reject_requires_reason(self):
		pending = _sample_approval(workflow_state=STATE_SUBMITTED, unit_price=0.45)

		# Altering price while submitted is blocked
		with self.assertRaises(DomainValidationError):
			validate_workflow_transition(
				user="mgr@example.com",
				roles=[MANAGER_ROLE],
				prev_state=STATE_SUBMITTED,
				next_state=STATE_SUBMITTED,
				prev_doc=pending,
				curr_doc={**pending, "unit_price": 0.40},
			)

		# Altering supervisor signature or sample photos while submitted is blocked
		with self.assertRaises(DomainValidationError):
			validate_workflow_transition(
				user="mgr@example.com",
				roles=[MANAGER_ROLE],
				prev_state=STATE_SUBMITTED,
				next_state=STATE_SUBMITTED,
				prev_doc=pending,
				curr_doc={**pending, "supervisor_signature": "data:image/png;base64,TAMPER"},
			)
		with self.assertRaises(DomainValidationError):
			validate_workflow_transition(
				user="mgr@example.com",
				roles=[MANAGER_ROLE],
				prev_state=STATE_SUBMITTED,
				next_state=STATE_SUBMITTED,
				prev_doc=pending,
				curr_doc={**pending, "front_photo": "/files/tampered.jpg"},
			)
		with self.assertRaises(DomainValidationError):
			validate_workflow_transition(
				user="mgr@example.com",
				roles=[MANAGER_ROLE],
				prev_state=STATE_SUBMITTED,
				next_state=STATE_SUBMITTED,
				prev_doc=pending,
				curr_doc={**pending, "back_photo": "/files/tampered_back.jpg"},
			)
		# Changing IE time while submitted is blocked too
		with self.assertRaisesRegex(DomainValidationError, "ie_minutes"):
			validate_workflow_transition(
				user="mgr@example.com",
				roles=[MANAGER_ROLE],
				prev_state=STATE_SUBMITTED,
				next_state=STATE_SUBMITTED,
				prev_doc=pending,
				curr_doc={**pending, "ie_minutes": 7.25},
			)

		# Approving without manager signature is blocked
		with self.assertRaises(DomainValidationError):
			validate_workflow_transition(
				user="mgr@example.com",
				roles=[MANAGER_ROLE],
				prev_state=STATE_SUBMITTED,
				next_state=STATE_APPROVED,
				prev_doc=pending,
				curr_doc={**pending, "workflow_state": STATE_APPROVED, "manager_signature": ""},
			)

		# Altering price during approval is also blocked
		with self.assertRaises(DomainValidationError):
			validate_workflow_transition(
				user="mgr@example.com",
				roles=[MANAGER_ROLE],
				prev_state=STATE_SUBMITTED,
				next_state=STATE_APPROVED,
				prev_doc=pending,
				curr_doc={
					**pending,
					"unit_price": 0.40,
					"manager_signature": "data:image/png;base64,MGR",
					"workflow_state": STATE_APPROVED,
				},
			)

		# Approving with manager signature succeeds
		validate_workflow_transition(
			user="mgr@example.com",
			roles=[MANAGER_ROLE],
			prev_state=STATE_SUBMITTED,
			next_state=STATE_APPROVED,
			prev_doc=pending,
			curr_doc={
				**pending,
				"manager_signature": "data:image/png;base64,MGR",
				"workflow_state": STATE_APPROVED,
			},
		)

		# Reject without reason is blocked
		with self.assertRaises(DomainValidationError):
			validate_workflow_transition(
				user="mgr@example.com",
				roles=[MANAGER_ROLE],
				prev_state=STATE_SUBMITTED,
				next_state=STATE_REJECTED,
				prev_doc=pending,
				curr_doc={**pending, "workflow_state": STATE_REJECTED, "rejection_reason": "   "},
			)

		# Saving rejection reason while submitted, then rejecting succeeds
		with_reason = {**pending, "rejection_reason": "单价高于基准，请核实后重报"}
		validate_workflow_transition(
			user="mgr@example.com",
			roles=[MANAGER_ROLE],
			prev_state=STATE_SUBMITTED,
			next_state=STATE_SUBMITTED,
			prev_doc=pending,
			curr_doc=with_reason,
		)
		validate_workflow_transition(
			user="mgr@example.com",
			roles=[MANAGER_ROLE],
			prev_state=STATE_SUBMITTED,
			next_state=STATE_REJECTED,
			prev_doc=with_reason,
			curr_doc={**with_reason, "workflow_state": STATE_REJECTED},
		)

		# Supervisor revises rejected doc and resubmits (must have supervisor signature)
		rejected = {**with_reason, "workflow_state": STATE_REJECTED, "supervisor_signature": ""}
		with self.assertRaises(DomainValidationError):
			validate_workflow_transition(
				user="sup_knit@example.com",
				roles=["Piece Rate Knitting Supervisor"],
				prev_state=STATE_REJECTED,
				next_state=STATE_SUBMITTED,
				prev_doc=rejected,
				curr_doc={**rejected, "unit_price": 0.42, "workflow_state": STATE_SUBMITTED},
			)
		revised = {
			**rejected,
			"unit_price": 0.42,
			"supervisor_signature": "data:image/png;base64,SUP2",
			"workflow_state": STATE_SUBMITTED,
		}
		validate_workflow_transition(
			user="sup_knit@example.com",
			roles=["Piece Rate Knitting Supervisor"],
			prev_state=STATE_REJECTED,
			next_state=STATE_SUBMITTED,
			prev_doc=rejected,
			curr_doc=revised,
		)

	def test_duplicate_rate_key_separates_mode_supplier_process_and_date(self):
		k1 = duplicate_rate_key("EXAMPLE", "Buyer A", "ST-1", "缝盘", "A", "", "2026-11-19")
		k2 = duplicate_rate_key("EXAMPLE", "Buyer A", "ST-1", "缝盘", "S", "", "2026-11-19")
		k3 = duplicate_rate_key("EXAMPLE", "Buyer A", "ST-1", "缝盘", "10", "", "2026-11-19")
		k4 = duplicate_rate_key("EXAMPLE", "Buyer A", "ST-1", "缝盘", "A", "", "2026-11-25")
		self.assertEqual(len({k1, k2, k3, k4}), 4)

	def test_rate_selection_isolation_future_date_and_estimated_fee(self):
		v1_group_a = _sample_approval(
			name="PRA-001",
			stage_process="缝盘",
			rate_uom=LINKING_RATE_UOM,
			work_mode="A",
			unit_price=0.45,
			effective_date="2026-11-19",
			workflow_state=STATE_APPROVED,
			docstatus=1,
			version_no=1,
			approved_on="2026-11-19 10:00:00",
		)
		v2_future = _sample_approval(
			name="PRA-002",
			stage_process="缝盘",
			rate_uom=LINKING_RATE_UOM,
			work_mode="A",
			unit_price=0.55,
			effective_date="2026-11-25",
			workflow_state=STATE_APPROVED,
			docstatus=1,
			version_no=2,
			approved_on="2026-11-19 11:00:00",
		)
		unapproved_pending = _sample_approval(
			name="PRA-003",
			stage_process="缝盘",
			rate_uom=LINKING_RATE_UOM,
			work_mode="A",
			unit_price=0.99,
			effective_date="2026-11-18",
			workflow_state=STATE_SUBMITTED,
			docstatus=0,
		)
		group_s = _sample_approval(
			name="PRA-004",
			stage_process="缝盘",
			rate_uom=LINKING_RATE_UOM,
			work_mode="S",
			supplier="",
			unit_price=0.62,
			effective_date="2026-11-19",
			workflow_state=STATE_APPROVED,
			docstatus=1,
			version_no=1,
		)

		candidates = [v1_group_a, v2_future, unapproved_pending, group_s]

		# Pricing on 2026-11-19 picks v1 (0.45), ignores future v2 and unapproved pending 0.99
		picked = select_effective_rate(
			candidates,
			factory="EXAMPLE",
			customer="Buyer A",
			style_no="ST-1001",
			process="缝盘",
			work_mode="A",
			supplier="",
			pricing_date="2026-11-19",
		)
		self.assertIsNotNone(picked)
		self.assertEqual(picked["name"], "PRA-001")
		self.assertEqual(compute_estimated_fee(100, picked["unit_price"]), 45.00)

		# Pricing on 2026-11-25 picks v2 (0.55)
		picked_future = select_effective_rate(
			candidates,
			factory="EXAMPLE",
			customer="Buyer A",
			style_no="ST-1001",
			process="缝盘",
			work_mode="A",
			supplier="",
			pricing_date="2026-11-25",
		)
		self.assertEqual(picked_future["name"], "PRA-002")

		# Pricing before any effective rate returns None (never 0)
		missing_early = select_effective_rate(
			candidates,
			factory="EXAMPLE",
			customer="Buyer A",
			style_no="ST-1001",
			process="缝盘",
			work_mode="A",
			supplier="",
			pricing_date="2026-11-18",
		)
		self.assertIsNone(missing_early)

		# Group C does NOT cross-match Group S or Group A
		missing_group_c = select_effective_rate(
			candidates,
			factory="EXAMPLE",
			customer="Buyer A",
			style_no="ST-1001",
			process="缝盘",
			work_mode="C",
			supplier="",
			pricing_date="2026-11-19",
		)
		self.assertIsNone(missing_group_c)

		# Group S matches exact Group S rate
		picked_group_s = select_effective_rate(
			candidates,
			factory="EXAMPLE",
			customer="Buyer A",
			style_no="ST-1001",
			process="缝盘",
			work_mode="S",
			supplier="",
			pricing_date="2026-11-19",
		)
		self.assertEqual(picked_group_s["name"], "PRA-004")

		# Exact Decimal rounding check
		self.assertEqual(compute_estimated_fee(3, 0.145), 0.44)
		with self.assertRaises(DomainValidationError):
			compute_estimated_fee(0, 0.45)

	def test_multi_group_approval_preserves_exact_group_scope_and_effective_order(self):
		self.assertEqual(normalize_approval_work_groups(" 10, A, A, 1 "), "A,1,10")
		with self.assertRaises(DomainValidationError):
			normalize_approval_work_groups("A, UNKNOWN")
		with self.assertRaises(DomainValidationError):
			normalize_approval_work_groups("")
		all_groups = normalize_approval_work_groups(",".join(reversed(WORK_GROUPS)))
		self.assertEqual(all_groups, ",".join(WORK_GROUPS))
		self.assertLessEqual(len(all_groups), 140)

		legacy = _sample_approval(name="PRA-old", work_mode="A", workflow_state=STATE_APPROVED,
			docstatus=1, version_no=11, effective_date="2026-11-19")
		shared = _sample_approval(name="PRA-shared", work_mode="A,10,XY", workflow_state=STATE_APPROVED,
			docstatus=1, version_no=12, effective_date="2026-11-20")
		validate_rate_approval_fields(shared)

		for group, day, expected in (
			("A", "2026-11-19", legacy),
			("A", "2026-11-20", shared),
			("10", "2026-11-20", shared),
			("XY", "2026-11-20", shared),
			("1", "2026-11-20", None),
		):
			with self.subTest(group=group, day=day):
				self.assertEqual(select_effective_rate(
					[legacy, shared], factory=shared["factory"], customer=shared["customer"],
					style_no=shared["style_no"], process=shared["stage_process"],
					work_mode=group, supplier="", pricing_date=day,
				), expected)

	def test_linking_subprocesses_breakdown_and_special_items(self):
		main_rows = default_linking_rows()
		tz_rows = default_tiaozhuang_rows()
		self.assertEqual(
			[r["sub_process"] for r in main_rows],
			[
				"A1-锁眼", "A2-对膊", "B/C-上袖/埋夹", "B-上袖", "C-埋夹",
				"D1-胸贴", "D2-上领", "D3-口袋", "D4-埋咀", "E-查缝",
			],
		)
		self.assertEqual(
			[r["sub_process"] for r in tz_rows],
			[
				"D4-拆下栏", "E2-查挑", "F-挑撞", "F1-钩线头", "G-挑咀",
				"G1-加针", "G2-挑贴", "H-照灯", "H2-照灯", "I-补衣",
			],
		)
		self.assertEqual(
			[r["item_code"] for r in main_rows if r["is_special"]],
			["B/C", "D1", "D2", "D3", "D4"],
		)
		self.assertEqual([r["item_code"] for r in tz_rows if r["is_special"]], [])

		# 缝盘 requires 打（12件） UOM
		bad_uom_doc = _sample_approval(
			stage_process="缝盘",
			rate_uom="件",
			unit_price=0,
			linking_items=main_rows,
			tiaozhuang_items=tz_rows,
		)
		with self.assertRaises(DomainValidationError):
			validate_rate_approval_fields(bad_uom_doc)

		# Draft allows partial prices
		partial_draft = _sample_approval(
			stage_process="缝盘",
			owner="sup_linking@example.com",
			submitted_by="sup_linking@example.com",
			rate_uom=LINKING_RATE_UOM,
			unit_price=0,
			linking_items=main_rows,
			tiaozhuang_items=tz_rows,
		)
		validate_rate_approval_fields(partial_draft)

		# Fill ordinary items + D2 only (leave D1, D3, and E empty first to verify ordinary E blocks submit)
		partial_main = default_linking_rows(
			[
				{"item_code": "A1", "unit_price": 0.35},
				{"item_code": "A2", "unit_price": 0.45},
				{"item_code": "B", "unit_price": 0.70},
				{"item_code": "C", "unit_price": 0.50},
				{"item_code": "D2", "unit_price": 0.80},
			]
		)
		complete_tz = default_tiaozhuang_rows(
			[
				{"item_code": "D4", "unit_price": 0.05},
				{"item_code": "E2", "unit_price": 0.05},
				{"item_code": "F", "unit_price": 1.50},
				{"item_code": "F1", "unit_price": 0.05},
				{"item_code": "G", "unit_price": 0.30},
				{"item_code": "G1", "unit_price": 0.05},
				{"item_code": "G2", "unit_price": 0.05},
				{"item_code": "H", "unit_price": 0.40},
				{"item_code": "H2", "unit_price": 0.05},
				{"item_code": "I", "unit_price": 0.60},
			]
		)
		with self.assertRaises(DomainValidationError) as ctx:
			validate_linking_subitems(partial_main, complete_tz, require_all_ordinary=True)
		self.assertIn("E-查缝", str(ctx.exception))

		# Fill E-查缝; omit D1 and D3 -> valid for submission, and stripped for manager view
		full_main = default_linking_rows(
			[
				*[r for r in partial_main if r["item_code"] != "E"],
				{"item_code": "E", "unit_price": 0.50},
			]
		)
		validate_linking_subitems(full_main, complete_tz, require_all_ordinary=True)
		stripped_main = default_linking_rows(full_main, include_empty_special=False)
		self.assertEqual(
			[r["item_code"] for r in stripped_main],
			["A1", "A2", "B", "C", "D2", "E"],
		)
		total = compute_linking_total_price(stripped_main, complete_tz)
		self.assertEqual(total, 6.4)

		submitted_linking = _sample_approval(
			stage_process="缝盘",
			owner="sup_linking@example.com",
			submitted_by="sup_linking@example.com",
			rate_uom=LINKING_RATE_UOM,
			unit_price=total,
			linking_items=stripped_main,
			tiaozhuang_items=complete_tz,
			workflow_state=STATE_SUBMITTED,
		)
		# Submitting transition passes
		validate_workflow_transition(
			user="sup_linking@example.com",
			roles=["Piece Rate Linking Supervisor"],
			prev_state=STATE_DRAFT,
			next_state=STATE_SUBMITTED,
			prev_doc={**submitted_linking, "workflow_state": STATE_DRAFT},
			curr_doc=submitted_linking,
		)
		# Manager cannot tamper with linking_items or tiaozhuang_items in 已提交
		tampered_tz = default_tiaozhuang_rows(
			[{**r, "unit_price": 0.10} if r["item_code"] == "F" else r for r in complete_tz]
		)
		with self.assertRaises(DomainValidationError):
			validate_workflow_transition(
				user="mgr@example.com",
				roles=[MANAGER_ROLE],
				prev_state=STATE_SUBMITTED,
				next_state=STATE_SUBMITTED,
				prev_doc=submitted_linking,
				curr_doc={**submitted_linking, "tiaozhuang_items": tampered_tz},
			)
		# Manager approves with signature
		validate_workflow_transition(
			user="mgr@example.com",
			roles=[MANAGER_ROLE],
			prev_state=STATE_SUBMITTED,
			next_state=STATE_APPROVED,
			prev_doc=submitted_linking,
			curr_doc={
				**submitted_linking,
				"manager_signature": "data:image/png;base64,MGR",
				"workflow_state": STATE_APPROVED,
			},
		)

	def test_legacy_combined_amount_stays_intact_until_separate_amounts_are_entered(self):
		old_rows = [{"item_code": "B/C", "sub_process": "B/C-上袖/埋夹", "unit_price": 1.20, "remarks": "旧合同"}]
		draft = default_linking_rows(old_rows, include_empty_special=False)
		by_code = {row["item_code"]: row for row in draft}
		self.assertEqual(by_code["B/C"]["unit_price"], 1.20)
		self.assertEqual(by_code["B/C"]["remarks"], "旧合同")
		self.assertEqual((by_code["B"]["unit_price"], by_code["C"]["unit_price"]), (0, 0))
		self.assertEqual(compute_linking_total_price(draft, []), 1.20)
		self.assertEqual(default_linking_rows(draft, include_empty_special=False), draft)

		pending = _sample_approval(
			stage_process="缝盘", rate_uom=LINKING_RATE_UOM, unit_price=1.20,
			linking_items=old_rows, workflow_state=STATE_SUBMITTED,
		)
		validate_rate_approval_fields(pending)
		validate_workflow_transition(
			user="mgr@example.com", roles=[MANAGER_ROLE], prev_state=STATE_SUBMITTED,
			next_state=STATE_APPROVED, prev_doc=pending,
			curr_doc={**pending, "workflow_state": STATE_APPROVED, "manager_signature": "test-signature"},
		)

		by_code["B"]["unit_price"] = 0.8
		by_code["C"]["unit_price"] = 0.4
		with self.assertRaisesRegex(DomainValidationError, "请先清零"):
			validate_linking_subitems(draft, [], require_all_ordinary=False)
		by_code["B/C"]["unit_price"] = 0
		validate_linking_subitems(draft, [], require_all_ordinary=False)
		self.assertEqual(compute_linking_total_price(draft, []), 1.20)

	def test_all_linking_processes_may_be_left_unpriced(self):
		# Temporary rule: submission and approval must not require a price on
		# every ordinary 缝盘 process.
		zero_main = default_linking_rows([{"item_code": code, "unit_price": 0} for code in
			["A1", "A2", "B", "C", "E"]])
		zero_tz = default_tiaozhuang_rows([{"item_code": code, "unit_price": 0} for code in
			["F", "H", "I", "G"]])
		draft = _sample_approval(
			stage_process="缝盘",
			owner="sup_linking@example.com",
			submitted_by="sup_linking@example.com",
			rate_uom=LINKING_RATE_UOM,
			unit_price=0,
			linking_items=zero_main,
			tiaozhuang_items=zero_tz,
		)
		validate_rate_approval_fields(draft)
		submitted = {**draft, "workflow_state": STATE_SUBMITTED}
		validate_workflow_transition(
			user="sup_linking@example.com",
			roles=["Piece Rate Linking Supervisor"],
			prev_state=STATE_DRAFT,
			next_state=STATE_SUBMITTED,
			prev_doc=draft,
			curr_doc=submitted,
		)
		validate_workflow_transition(
			user="mgr@example.com",
			roles=[MANAGER_ROLE],
			prev_state=STATE_SUBMITTED,
			next_state=STATE_APPROVED,
			prev_doc=submitted,
			curr_doc={**submitted, "manager_signature": "data:image/png;base64,MGR",
				"workflow_state": STATE_APPROVED},
		)

	def test_linking_premium_calculation_validation_and_immutability(self):
		main_rows = default_linking_rows(
			[
				{"item_code": "A1", "unit_price": 0.35},
				{"item_code": "A2", "unit_price": 0.45},
				{"item_code": "B", "unit_price": 0.70},
				{"item_code": "C", "unit_price": 0.50},
				{"item_code": "D2", "unit_price": 0.80},
				{"item_code": "E", "unit_price": 0.50},
			],
			include_empty_special=False,
		)
		complete_tz = default_tiaozhuang_rows(
			[
				{"item_code": "F", "unit_price": 1.50},
				{"item_code": "H", "unit_price": 0.40},
				{"item_code": "I", "unit_price": 0.60},
				{"item_code": "G", "unit_price": 0.30},
			]
		)

		self.assertEqual(normalize_linking_premium(None), 0.0)
		self.assertEqual(normalize_linking_premium(""), 0.0)
		self.assertEqual(normalize_linking_premium(0), 0.0)
		self.assertEqual(normalize_linking_premium("0.55556"), 0.5556)
		with self.assertRaises(DomainValidationError):
			normalize_linking_premium(-0.01)

		self.assertEqual(compute_linking_total_price(main_rows, complete_tz), 6.1)
		self.assertEqual(compute_linking_total_price(main_rows, complete_tz, None), 6.1)
		self.assertEqual(compute_linking_total_price(main_rows, complete_tz, ""), 6.1)
		self.assertEqual(compute_linking_total_price(main_rows, complete_tz, 0), 6.1)
		self.assertEqual(compute_linking_total_price(main_rows, complete_tz, 0.55), 6.65)
		self.assertEqual(compute_linking_total_price(main_rows, complete_tz, "0.12345"), 6.2235)
		with self.assertRaises(DomainValidationError):
			compute_linking_total_price(main_rows, complete_tz, -0.5)

		bad_premium_doc = _sample_approval(
			stage_process="缝盘",
			rate_uom=LINKING_RATE_UOM,
			linking_premium=-0.1,
			unit_price=6.0,
			linking_items=main_rows,
			tiaozhuang_items=complete_tz,
		)
		with self.assertRaises(DomainValidationError):
			validate_rate_approval_fields(bad_premium_doc)

		submitted_doc = _sample_approval(
			stage_process="缝盘",
			owner="sup_linking@example.com",
			submitted_by="sup_linking@example.com",
			rate_uom=LINKING_RATE_UOM,
			linking_premium=0.55,
			unit_price=6.65,
			linking_items=main_rows,
			tiaozhuang_items=complete_tz,
			workflow_state=STATE_SUBMITTED,
		)
		with self.assertRaises(DomainValidationError):
			validate_workflow_transition(
				user="mgr@example.com",
				roles=[MANAGER_ROLE],
				prev_state=STATE_SUBMITTED,
				next_state=STATE_SUBMITTED,
				prev_doc=submitted_doc,
				curr_doc={**submitted_doc, "linking_premium": 0.99},
			)

		# None / "" / 0 / 0.0 compare equal while submitted
		zero_submitted = {**submitted_doc, "linking_premium": None, "unit_price": 6.1}
		validate_workflow_transition(
			user="mgr@example.com",
			roles=[MANAGER_ROLE],
			prev_state=STATE_SUBMITTED,
			next_state=STATE_APPROVED,
			prev_doc=zero_submitted,
			curr_doc={
				**zero_submitted,
				"linking_premium": 0.0,
				"manager_signature": "data:image/png;base64,MGR",
				"workflow_state": STATE_APPROVED,
			},
		)

	def test_linking_finishing_work_groups_and_process_routing(self):
		new_codes = ("YX", "SX", "JY", "XT", "SF", "SYM", "FX", "YDJ", "YDC", "JN", "JH", "LF", "GL", "GT", "YF")
		knitting_codes = ("A", "S", "XY", "FX", "DFHD", "FQ", "SYM", "JYF", "XT", "HX", "HT", "HS", "YX", "JH", "GL", "XR", "BL", "ZCZ")
		linking_flat = tuple(g for row in work_group_rows_for_process("缝盘") for g in row)
		finishing_flat = tuple(g for row in work_group_rows_for_process("后整") for g in row)
		knitting_flat = tuple(g for row in work_group_rows_for_process("织机") for g in row)

		self.assertEqual(len(linking_flat), 35)
		self.assertEqual(linking_flat, finishing_flat)
		for code in new_codes:
			self.assertIn(code, linking_flat)
			validate_rate_approval_fields(_sample_approval(stage_process="后整", work_mode=code, unit_price=1.2))
		self.assertNotIn("DFHD", linking_flat)
		self.assertNotIn("ZCZ", linking_flat)

		self.assertEqual(knitting_flat, knitting_codes)
		self.assertEqual(len(knitting_flat), 18)
		for code in knitting_codes:
			validate_rate_approval_fields(_sample_approval(stage_process="织机", work_mode=code, unit_price=1.2))


if __name__ == "__main__":
	unittest.main()
