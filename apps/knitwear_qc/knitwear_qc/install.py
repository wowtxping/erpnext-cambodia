import frappe

PAGE_NAME = "worker-quality-dashboard"

COMMON_STAGE_CHECKS = (
	"主唛 Main Label",
	"价钱牌 Price Ticket",
	"尺寸 Size",
	"配辅料 Accessories",
	"包装 Packing",
	"箱唛 Carton Mark",
	"款式 Style",
	"挂牌 Hang Tag",
	"贴纸 Sticker",
	"装箱 Packing List",
	"洗水唛 Care Label",
)

STAGE_CHECKLIST_TEMPLATES = {
	"织机 Knitting": (
		'拉力/字码 ±1/16寸 Tension/Stitch Length ±1/16"',
		'拉长 ±6/8寸 Stretch ±6/8"',
		"组织与下数一致 Stitch Structure & Courses",
		"转数/支数 Courses / Yarn Count",
		"明收/暗收次数和转数 Visible/Hidden Decreases",
		"收加针的边留针 Edge Stitches at Inc/Dec",
		"提花/搬针与确认样一致 Jacquard/Transfer vs Sample",
		"配色顺序 Colour Sequence",
		"附件放眼大小 Accessory / Eyelet Size",
	),
	"缝盘 Linking": (
		"锁眼 Lockstitch",
		"对膊 Shoulder Match",
		"上袖 Sleeve Attaching",
		"埋夹 Side Seam",
		"上领 Collar Attaching",
		"上胸贴 Chest Facing",
		"上夹圈 Armhole Trim",
		"上口袋 Pocket Attaching",
		"缝中骨 Center Back Seam",
		"上衫脚 Bottom Hem",
		"上帽 Hood Attaching",
	),
	"中期 In-line": (
		"主唛 Main Label",
		"尺寸 Size",
		"配辅料 Accessories",
		"款式 Style",
		"洗水唛 Care Label",
	),
	"首件 Initial": COMMON_STAGE_CHECKS,
	"后整 Finishing": COMMON_STAGE_CHECKS,
	"预尾期 Prefinal": COMMON_STAGE_CHECKS,
	"尾期 Final": COMMON_STAGE_CHECKS,
}


def ensure_page():
	if frappe.db.exists("Page", PAGE_NAME):
		return
	doc = frappe.get_doc(
		{
			"doctype": "Page",
			"page_name": PAGE_NAME,
			"title": "QA品质实时看板 QA Quality Dashboard",
			"module": "QC Dashboards",
			"standard": "Yes",
			"system_page": 0,
			"icon": "quality",
		}
	)
	doc.name = PAGE_NAME
	doc.flags.name_set = True
	doc.flags.ignore_validate = True
	doc.flags.do_not_update_json = True
	doc.insert(ignore_permissions=True)


def _ensure_parameter(name: str) -> None:
	if frappe.db.exists("Quality Inspection Parameter", name):
		return
	doc = frappe.get_doc(
		{
			"doctype": "Quality Inspection Parameter",
			"parameter": name,
			"description": name,
		}
	)
	doc.insert(ignore_permissions=True)


def ensure_stage_inspection_templates() -> None:
	if not frappe.db.exists("DocType", "Quality Inspection Template"):
		return
	for tpl_name, items in STAGE_CHECKLIST_TEMPLATES.items():
		for item_name in items:
			_ensure_parameter(item_name)
		rows = [
			{
				"specification": item_name,
				"value": "接受 Accept",
				"numeric": 0,
				"formula_based_criteria": 0,
			}
			for item_name in items
		]
		if frappe.db.exists("Quality Inspection Template", tpl_name):
			doc = frappe.get_doc("Quality Inspection Template", tpl_name)
			if not doc.item_quality_inspection_parameter:
				doc.set("item_quality_inspection_parameter", rows)
				doc.save(ignore_permissions=True)
		else:
			doc = frappe.get_doc(
				{
					"doctype": "Quality Inspection Template",
					"quality_inspection_template_name": tpl_name,
					"item_quality_inspection_parameter": rows,
				}
			)
			doc.insert(ignore_permissions=True)


# 各工序 QC 报告的角色：需要在「生产单」上可读，否则报告里的生产单链接搜不到。
QC_REPORT_ROLES = (
	"QC九点测试", "QC前查", "QC前查照灯", "QC包装挂牌抽查", "QC复查", "QC总查",
	"QC服装湿度测试", "QC查片", "QC查缝", "QC检针", "QC洗水巡检", "QC洗水工艺",
	"QC烫衣度尺", "QC纽扣拉力", "QC织机巡检", "QC缝盘巡检", "QC缝盘照灯", "QC车唛巡检",
)


def ensure_order_read_permission() -> None:
	"""给各工序 QC 角色在生产单上的只读权限（报告里选生产单要用）。"""
	from frappe.permissions import add_permission

	for role in QC_REPORT_ROLES:
		if not frappe.db.exists("Role", role):
			continue
		filters = {"parent": "Production Order", "role": role, "permlevel": 0, "if_owner": 0}
		if not frappe.db.exists("Custom DocPerm", filters):
			add_permission("Production Order", role)
		name = frappe.db.get_value("Custom DocPerm", filters, "name")
		if name:
			frappe.db.set_value("Custom DocPerm", name, {"read": 1, "report": 1}, update_modified=False)


def ensure_quality_inspection_permissions() -> None:
	"""Allow QCs and supervisors (QC Inspector) to delete their own Quality Inspection drafts."""
	if not frappe.db.exists("Custom DocPerm", {"parent": "Quality Inspection"}):
		return

	specs = (
		{
			"default_name": "noasl8b7vs",
			"if_owner": 0,
			"read": 1,
			"write": 1,
			"create": 1,
			"delete": 0,
			"submit": 1,
			"cancel": 0,
			"amend": 0,
		},
		{
			"default_name": "qciqiowndel",
			"if_owner": 1,
			"read": 1,
			"write": 1,
			"create": 0,
			"delete": 1,
			"submit": 0,
			"cancel": 0,
			"amend": 0,
		},
	)
	for spec in specs:
		values = {k: v for k, v in spec.items() if k != "default_name"}
		existing = frappe.db.get_value(
			"Custom DocPerm",
			{
				"parent": "Quality Inspection",
				"role": "QC Inspector",
				"permlevel": 0,
				"if_owner": spec["if_owner"],
			},
			"name",
		)
		if existing:
			doc = frappe.get_doc("Custom DocPerm", existing)
			doc.update(values)
			doc.save(ignore_permissions=True)
		else:
			doc = frappe.get_doc(
				{
					"doctype": "Custom DocPerm",
					"parent": "Quality Inspection",
					"role": "QC Inspector",
					"permlevel": 0,
					**values,
				}
			)
			doc.insert(ignore_permissions=True, set_name=spec["default_name"])

	frappe.clear_cache(doctype="Quality Inspection")


VALID_WORK_GROUPS = (
	"A", "S", "C", "2", "3",
	"1", "4", "6", "9", "11",
	"12", "13", "16", "18", "19", "21",
	"8", "10", "15", "20",
	"YX", "SX", "JY", "XT", "SF",
	"SYM", "FX", "YDJ", "YDC", "JN",
	"JH", "LF", "GL", "GT", "YF",
	"XY", "DFHD", "FQ", "JYF", "HX",
	"HT", "HS", "XR", "BL", "ZCZ",
)


def cleanup_legacy_workshop_values() -> None:
	"""Clear legacy factory strings from Quality Inspection.workshop now that it stores work groups."""
	if not frappe.db.has_column("Quality Inspection", "workshop"):
		return
	frappe.db.sql(
		"""UPDATE `tabQuality Inspection`
		   SET workshop = ''
		   WHERE IFNULL(workshop, '') != ''
		     AND workshop NOT IN %s""",
		(VALID_WORK_GROUPS,),
	)


def cleanup_legacy_garment_no_backfill() -> None:
	"""Reset column-default garment_no=1 backfills on legacy multi-defect Quality Inspections."""
	if not frappe.db.has_column("QC Defect Log", "garment_no"):
		return
	has_is_child = frappe.db.has_column("QC Defect Log", "is_child")
	child_guard = "AND SUM(IFNULL(d.is_child, 0)) = 0" if has_is_child else ""
	frappe.db.sql(
		f"""UPDATE `tabQC Defect Log` dl
		   INNER JOIN (
		       SELECT qi.name
		       FROM `tabQuality Inspection` qi
		       INNER JOIN `tabQC Defect Log` d ON d.parent = qi.name
		       WHERE (IFNULL(qi.critical_count, 0) + IFNULL(qi.major_count, 0) + IFNULL(qi.minor_count, 0)) > 1
		       GROUP BY qi.name
		       HAVING MIN(IFNULL(d.garment_no, 0)) = 1
		          AND MAX(IFNULL(d.garment_no, 0)) = 1
		          AND COUNT(*) > 1
		          {child_guard}
		   ) legacy ON legacy.name = dl.parent
		   SET dl.garment_no = 0"""
	)


def backfill_defect_qty() -> None:
	"""Give legacy defect rows a 疵点数量 equal to their old recorded quantity.

	New rows carry qty (疵品数量 / defective pieces) and defect_qty (疵点数量 /
	defect points); rows created before the split only had qty, which then held
	the defect-point count.
	"""
	if not frappe.db.has_column("QC Defect Log", "defect_qty"):
		return
	frappe.db.sql(
		"""UPDATE `tabQC Defect Log`
		   SET defect_qty = GREATEST(IFNULL(qty, 0), 1)
		   WHERE IFNULL(defect_qty, 0) < IFNULL(qty, 0)"""
	)


def ensure_remember_me_session_expiry() -> None:
	"""Raise System Settings.session_expiry to support 1-year Remember Me sessions."""
	if not frappe.db.exists("DocType", "System Settings"):
		return

	from frappe.sessions import get_expiry_in_seconds

	from knitwear_qc.remember_me import REMEMBER_ME_EXPIRY, REMEMBER_ME_SYSTEM_SESSION_EXPIRY

	current = frappe.db.get_single_value("System Settings", "session_expiry")
	current_seconds = 0
	if current:
		text = str(current).strip()
		if len(text.split(":")) == 2:
			text = f"{text}:00"
		if len(text.split(":")) == 3:
			current_seconds = get_expiry_in_seconds(text)

	target_seconds = get_expiry_in_seconds(REMEMBER_ME_EXPIRY)
	if current_seconds < target_seconds:
		frappe.db.set_single_value("System Settings", "session_expiry", REMEMBER_ME_SYSTEM_SESSION_EXPIRY)
		frappe.cache.delete_value("system_settings")


def set_default_desktop_icon_style():
	"""Set the site's shared desktop icon style on install or upgrade."""
	if frappe.db.get_single_value("Desktop Settings", "icon_style") != "Subtle":
		frappe.db.set_single_value("Desktop Settings", "icon_style", "Subtle")
		frappe.db.after_commit.add(frappe.clear_cache)


def after_install():
	ensure_page()
	ensure_stage_inspection_templates()
	ensure_quality_inspection_permissions()
	ensure_order_read_permission()
	cleanup_legacy_workshop_values()
	cleanup_legacy_garment_no_backfill()
	backfill_defect_qty()
	ensure_remember_me_session_expiry()
	set_default_desktop_icon_style()


def after_migrate():
	ensure_page()
	ensure_stage_inspection_templates()
	ensure_quality_inspection_permissions()
	ensure_order_read_permission()
	cleanup_legacy_workshop_values()
	cleanup_legacy_garment_no_backfill()
	backfill_defect_qty()
	# Session expiry is raised once by patches/raise_session_expiry_for_remember_me;
	# re-running it on every migrate would undo an admin who lowers it later.
