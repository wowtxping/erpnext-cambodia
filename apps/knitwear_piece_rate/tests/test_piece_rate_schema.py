"""Offline schema & local stack integration sanity tests for knitwear_piece_rate."""

from __future__ import annotations

import json
from pathlib import Path
import unittest

APP_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = APP_ROOT.parents[1]
PKG_ROOT = APP_ROOT / "knitwear_piece_rate"
DOCTYPE_ROOT = PKG_ROOT / "knitwear_piece_rate" / "doctype"


class PieceRateSchemaTests(unittest.TestCase):
	def test_required_doctypes_and_fields_present(self):
		approval = json.loads((DOCTYPE_ROOT / "style_piece_rate_approval" / "style_piece_rate_approval.json").read_text(encoding="utf-8"))
		self.assertEqual(approval["is_submittable"], 1)
		approval_fields = {f["fieldname"]: f for f in approval["fields"]}
		for req in (
			"production_order",
			"factory",
			"customer",
			"style_no",
			"stage_process",
			"work_mode",
			"supplier",
			"rate_uom",
			"currency",
			"linking_premium",
			"unit_price",
			"effective_date",
			"remarks",
			"linking_note",
			"linking_items",
			"tiaozhuang_items",
			"sample_photo_panel",
			"front_photo",
			"back_photo",
			"supervisor_signature",
			"manager_signature",
			"workflow_state",
			"rejection_reason",
			"version_no",
		):
			self.assertIn(req, approval_fields, f"missing field {req}")
		self.assertEqual(approval_fields["stage_process"]["options"], "\n织机\n缝盘\n后整")
		self.assertEqual(approval_fields["work_mode"]["fieldtype"], "Data")
		self.assertEqual(approval_fields["work_mode"]["label"], "组别")
		self.assertEqual(approval_fields["style_no"]["search_index"], 1)
		self.assertEqual(approval_fields["supplier"]["hidden"], 1)
		self.assertEqual(approval_fields["rate_uom"]["options"], "\n件\n片\n道\n打（12件）")
		# IE time: one field shared by 织机/缝盘/后整 (no depends_on), minutes per piece
		ie = approval_fields["ie_minutes"]
		self.assertEqual(ie["fieldtype"], "Float")
		self.assertIn("分钟/件", ie["label"])
		self.assertNotIn("depends_on", ie)
		order = approval["field_order"]
		self.assertEqual(order.index("ie_minutes"), order.index("unit_price") + 1)

		cost = json.loads((DOCTYPE_ROOT / "production_piece_cost" / "production_piece_cost.json").read_text(encoding="utf-8"))
		self.assertEqual(cost["is_submittable"], 1)
		cost_fields = {f["fieldname"]: f for f in cost["fields"]}
		for req in (
			"production_order",
			"style_no",
			"stage_process",
			"batch_no",
			"work_mode",
			"supplier",
			"pricing_date",
			"planned_qty",
			"rate_approval",
			"rate_version",
			"locked_unit_price",
			"estimated_processing_fee",
		):
			self.assertIn(req, cost_fields, f"missing field {req}")
		self.assertEqual(cost_fields["rate_approval"]["read_only"], 1)
		self.assertEqual(cost_fields["locked_unit_price"]["read_only"], 1)
		self.assertEqual(cost_fields["estimated_processing_fee"]["read_only"], 1)

		self.assertEqual(approval_fields["effective_date"].get("default"), "Today")
		self.assertEqual(approval_fields["supervisor_signature"]["fieldtype"], "Signature")
		self.assertEqual(approval_fields["manager_signature"]["fieldtype"], "Signature")
		self.assertEqual(approval_fields["front_photo"]["fieldtype"], "Attach Image")
		self.assertEqual(approval_fields["back_photo"]["fieldtype"], "Attach Image")
		self.assertEqual(approval_fields["sample_photo_panel"]["fieldtype"], "HTML")
		self.assertEqual(approval_fields["linking_items"]["fieldtype"], "Table")
		self.assertEqual(approval_fields["linking_items"]["options"], "Style Piece Rate Linking Item")
		self.assertEqual(approval_fields["tiaozhuang_items"]["fieldtype"], "Table")
		self.assertEqual(approval_fields["tiaozhuang_items"]["options"], "Style Piece Rate Linking Item")
		self.assertIn("打（12件）", approval_fields["rate_uom"]["options"])
		self.assertIn("打（12件）", cost_fields["rate_uom"]["options"])

		linking_item = json.loads(
			(DOCTYPE_ROOT / "style_piece_rate_linking_item" / "style_piece_rate_linking_item.json").read_text(encoding="utf-8")
		)
		self.assertEqual(linking_item["istable"], 1)
		li_fields = {f["fieldname"]: f for f in linking_item["fields"]}
		for fn in ("item_code", "sub_process", "is_special", "unit_price", "remarks"):
			self.assertIn(fn, li_fields)
		self.assertEqual(linking_item["field_order"][0], "unit_price")
		self.assertEqual(linking_item["field_order"][1], "sub_process")
		self.assertEqual(li_fields["item_code"].get("in_list_view", 0), 0)
		self.assertEqual(li_fields["unit_price"]["label"], "单价$/打")
		self.assertEqual(li_fields["unit_price"]["columns"], 1)
		self.assertEqual(li_fields["is_special"]["label"], "特殊工序")
		self.assertEqual(li_fields["sub_process"]["label"], "工序")
		self.assertEqual(li_fields["sub_process"]["width"], "92px")
		self.assertEqual(li_fields["sub_process"]["columns"], 1)

		self.assertIn("已提交", approval_fields["supervisor_signature"]["depends_on"])
		self.assertEqual(approval_fields["supervisor_signature"]["read_only"], 1)
		fo = approval["field_order"]
		self.assertEqual(approval_fields["linking_premium"]["fieldtype"], "Currency")
		self.assertEqual(approval_fields["linking_premium"]["options"], "currency")
		self.assertEqual(approval_fields["linking_premium"]["precision"], "4")
		self.assertIn("缝盘", approval_fields["linking_premium"]["depends_on"])
		self.assertEqual(fo.index("linking_premium"), fo.index("unit_price") - 1)
		self.assertLess(fo.index("style_no"), fo.index("sample_photo_panel"))
		self.assertLess(fo.index("sample_photo_panel"), fo.index("cb_basic"))
		self.assertLess(fo.index("sample_photo_panel"), fo.index("remarks"))
		self.assertGreater(fo.index("remarks"), fo.index("rejected_on"))

		form_js = (DOCTYPE_ROOT / "style_piece_rate_approval" / "style_piece_rate_approval.js").read_text(encoding="utf-8")
		for label in (
			"syncTopRightSubmitButton",
			"删除草稿",
			"完成并提交",
			"审批批准",
			"完成审批",
			"拍前幅照片",
			"拍后幅照片",
			"pra-sample-grid",
			".row-check",
			"frm.page.set_indicator",
			".page-indicator-pill",
			"window.ErpSignature.open(",
			'app: "knitwear_piece_rate"',
			"pra-group-grid",
			"WORK_GROUP_ROWS",
			"pra-group-row",
			'["A", "S", "C", "2", "3"]',
			'["1", "4", "6", "9", "11"]',
			'["12", "13", "16", "18", "19", "21"]',
			'["8", "10", "15", "20"]',
			'["YX", "SX", "JY", "XT", "SF"]',
			'["SYM", "FX", "YDJ", "YDC", "JN"]',
			'["JH", "LF", "GL", "GT", "YF"]',
			'["XY", "DFHD", "FQ", "JYF", "HX"]',
			'["HT", "HS", "XR", "BL", "ZCZ"]',
			'["A", "S", "XY", "FX", "DFHD"]',
			'["FQ", "SYM", "JYF", "XT", "HX"]',
			'["HT", "HS", "YX", "JH"]',
			'["GL", "XR", "BL", "ZCZ"]',
			"缝盘后整组别",
			"织机组别",
			'"grid-template-columns": "repeat(" + row.length + ",minmax(0,1fr))"',
			"选择组别",
			"checkDuplicateRateWarning",
			"linking_premium",
			"computeLinkingSubitemsTotal",
			"syncLinkingTotalPresentation",
			"缝盘合计单价（含溢价，美元/打·12件）",
			"window.ErpCamera.open",
			"landscape: false",
			"knitwear_preferred_rear_cam_id",
		):
			self.assertIn(label, form_js)
		self.assertNotIn("out.width = 640", form_js)
		self.assertNotIn('toDataURL("image/png")', form_js)

		list_js = (DOCTYPE_ROOT / "style_piece_rate_approval" / "style_piece_rate_approval_list.js").read_text(encoding="utf-8")
		for label in (
			"已提交",
			"已退回",
			"已批准",
			"草稿",
			"全部",
			"has_indicator_for_draft: true",
			"get_indicator(doc)",
			".pra-list-state-bar",
			".pra-list-quick-bar",
			"flex-wrap: nowrap",
			".pra-active-filters",
			'$host.find(".pra-list-quick-bar")',
			'mk(__("客款号"), false',
			'mk(__("客款号") + ": " + style',
			'[data-fieldname="status_field"]',
			'[data-fieldname="submitted_by"]',
			'[data-fieldname="unit_price"]',
			'[data-fieldname="effective_date"]',
			'[data-fieldname="stage_process"]',
			'[data-fieldname="production_order"]',
			"grid-template-columns: auto minmax(105px, auto) minmax(0, 1fr) auto !important",
			"justify-self: center !important",
			".list-row-col.list-subject[data-fieldname]",
			".list-row-col.list-subject > .select-like",
			".level-item:not(.select-like)",
			"pra-id-link",
			'frappe.set_route("Form", "Style Piece Rate Approval", docname)',
			"今天 Today",
			"本周 This Week",
			"本月 This Month",
			"全部 All",
			"待审批 Pending",
			"工序 Process",
			"主管 Supervisor",
			"客户 Customer",
			"get_list_filter_options",
			"pra-af-clear",
			'__("已选：")',
			'__("清空")',
		):
			self.assertIn(label, list_js)
		self.assertNotIn('__("已选筛选：")', list_js)
		self.assertNotIn('"✓ " + formatActiveFilterChip', list_js)
		self.assertNotIn("客款号 All styles", list_js)
		self.assertNotIn('"All styles"', list_js)
		self.assertNotIn('"Style: "', list_js)
		self.assertEqual(approval_fields["submitted_by"]["in_list_view"], 1)

		install_py = (PKG_ROOT / "install.py").read_text(encoding="utf-8")
		self.assertNotIn("override_status = 1", install_py)
		self.assertNotIn('"override_status": 1', install_py)
		self.assertIn("override_status = 0", install_py)
		self.assertIn('"计件单价审批"', install_py)
		self.assertNotIn('"款号计件单价审批"', install_py)
		self.assertIn('DEPT_SUPERVISOR_PROFILE = "部门主管"', install_py)
		self.assertIn('DEPT_SUPERVISOR_WORKSPACE = "缝盘主管"', install_py)
		self.assertIn("ensure_department_supervisor_profile_and_home()", install_py)
		# Permissions are managed by hand in ERPNext: the migrate hook must not
		# write any User (a Role Profile re-attached here wiped custom roles).
		self.assertNotIn("DEPT_SUPERVISORS", install_py)
		self.assertNotIn("user4@example.com", install_py)
		self.assertNotIn("user.save(ignore_permissions=True)", install_py)
		self.assertNotIn('user.get("role_profiles")', install_py)

		approval_py = (DOCTYPE_ROOT / "style_piece_rate_approval" / "style_piece_rate_approval.py").read_text(encoding="utf-8")
		self.assertIn("def check_duplicate_rate(", approval_py)
		self.assertNotIn("frappe.DuplicateEntryError", approval_py)

	def test_roles_fixture_matches_permissions(self):
		roles = json.loads((PKG_ROOT / "fixtures" / "role.json").read_text(encoding="utf-8"))
		role_names = {r["role_name"] for r in roles}
		self.assertEqual(
			role_names,
			{
				"Piece Rate Knitting Supervisor",
				"Piece Rate Linking Supervisor",
				"Piece Rate Finishing Supervisor",
				"Piece Rate Manager",
				"Piece Rate Cost User",
			},
		)

		approval = json.loads((DOCTYPE_ROOT / "style_piece_rate_approval" / "style_piece_rate_approval.json").read_text(encoding="utf-8"))
		perms = {p["role"]: p for p in approval["permissions"]}
		self.assertEqual(perms["Piece Rate Manager"].get("create", 0), 0)
		self.assertEqual(perms["Piece Rate Manager"].get("submit", 0), 1)
		self.assertEqual(perms["Piece Rate Manager"].get("delete", 0), 1)
		for sup in (
			"Piece Rate Knitting Supervisor",
			"Piece Rate Linking Supervisor",
			"Piece Rate Finishing Supervisor",
		):
			self.assertEqual(perms[sup].get("create", 0), 1)
			self.assertEqual(perms[sup].get("submit", 0), 0)
			self.assertEqual(perms[sup].get("delete", 0), 1)

	def test_local_stack_config_includes_piece_rate_and_fixes(self):
		compose = (REPO_ROOT / "local" / "compose.yaml").read_text(encoding="utf-8")
		self.assertIn("../apps/knitwear_piece_rate:/home/frappe/frappe-bench/apps/knitwear_piece_rate", compose)
		self.assertIn("bench set-config -gp server_script_enabled 1", compose)

		dockerfile = (REPO_ROOT / "local" / "Dockerfile").read_text(encoding="utf-8")
		self.assertIn("apps/knitwear_piece_rate", dockerfile)

		init_sh = (REPO_ROOT / "local" / "init-site.sh").read_text(encoding="utf-8")
		self.assertIn("--install-app knitwear_piece_rate", init_sh)
		self.assertIn("restart backend frontend", init_sh)

		restore_sh = (REPO_ROOT / "local" / "restore-backup.sh").read_text(encoding="utf-8")
		self.assertIn("is_encrypted_file", restore_sh)
		self.assertIn("--install-piece-rate", restore_sh)
		self.assertIn("restart backend frontend", restore_sh)


	def test_sample_camera_delegates_to_shared_portrait_camera(self):
		form_js = (DOCTYPE_ROOT / "style_piece_rate_approval" / "style_piece_rate_approval.js").read_text(encoding="utf-8")
		self.assertIn("window.ErpCamera.open", form_js)
		self.assertIn("landscape: false", form_js)
		self.assertNotIn("navigator.mediaDevices.getUserMedia", form_js)
		shared_cam = (REPO_ROOT / "scripts" / "shared_js" / "photo_camera.js").read_text(encoding="utf-8")
		self.assertIn("width: { ideal: 960 }, height: { ideal: 1280 }, aspectRatio: { ideal: 3 / 4 }", shared_cam)
		self.assertIn("calcPortraitCrop", shared_cam)
		self.assertIn(".erp-cam-frame", shared_cam)
		self.assertIn("aspect-ratio: 3 / 4", shared_cam)

if __name__ == "__main__":
	unittest.main()
