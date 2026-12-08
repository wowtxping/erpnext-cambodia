"""Idempotent installation and migration hooks for yarn_management."""

from __future__ import annotations

import json

import frappe

from yarn_management.domain.constants import (
	ALL_YARN_ROLES,
	DEFAULT_DEFECTIVE_YARN_LOCATION,
	DEFAULT_FIBER_STANDARDS,
	DEFAULT_YARN_DEFECTS,
	DEFAULT_YARN_SHELF_LOCATIONS,
	ROLE_PRODUCTION_MANAGER,
	ROLE_PROFILE_MAP,
)
from yarn_management.domain.standards import regain_to_moisture_content

WORKSPACE_NAME = "Yarn Management"
DEFAULT_PRINT_FORMAT = "Yarn Shade Lot Card A4"

ZH_TRANSLATIONS = {
	"Yarn Management": "纱线管理",
	"Yarn Fiber Standard": "纱线成分标准",
	"Yarn Defect": "纱线疵点代码",
	"Yarn Shelf Location": "纱线货架位置",
	"Yarn Receipt": "纱线接收单",
	"Yarn Receipt Item": "纱线接收明细",
	"Yarn Record": "纱线记录",
	"Yarn Quality Inspection": "纱线质检单",
	"Yarn Defect Log": "纱线疵点记录",
	"Yarn Shade Lot Card": "缸差对色表",
	"Yarn Shade Lot Card Item": "缸差对比明细",
	"Yarn Issue": "纱线出库单",
	"Yarn Issue Item": "纱线出库明细",
	"Yarn Return": "纱线退仓单",
	"Yarn Return Item": "纱线退仓明细",
	"Yarn Shade Lot Card A4": "缸差对色卡 A4",
	"Yarn Warehouse Supervisor": "纱线管理-仓库主管",
	"Yarn QC": "纱线管理-仓库QC",
	"Yarn QA": "纱线管理-QA审核",
	"Yarn Workshop User": "纱线管理-车间领退纱",
	"Yarn Viewer": "纱线管理-只读查看",
	"Yarn Merchandiser": "纱线管理-业务跟单",
	"Yarn Top-up Request": "补纱申请",
	"Yarn Top-up Request Item": "补纱申请明细",
}


def ensure_roles() -> None:
	for role_name in ALL_YARN_ROLES:
		if not frappe.db.exists("Role", role_name):
			frappe.get_doc({"doctype": "Role", "role_name": role_name, "desk_access": 1}).insert(ignore_permissions=True)


def ensure_role_profiles() -> None:
	if not frappe.db.exists("DocType", "Role Profile"):
		return
	for role_name, profile_name in ROLE_PROFILE_MAP.items():
		if not frappe.db.exists("Role", role_name):
			continue
		if frappe.db.exists("Role Profile", profile_name):
			rp = frappe.get_doc("Role Profile", profile_name)
			current = [r.role for r in (rp.roles or [])]
			if rp.role_profile != profile_name or current != [role_name]:
				rp.role_profile = profile_name
				rp.set("roles", [{"role": role_name}])
				rp.save(ignore_permissions=True)
		else:
			rp = frappe.new_doc("Role Profile")
			rp.role_profile = profile_name
			rp.set("roles", [{"role": role_name}])
			rp.insert(ignore_permissions=True)


def ensure_master_link_permissions() -> None:
	from frappe.permissions import add_permission

	for parent in ("Production Order", "Customer", "Completion Order"):
		if not frappe.db.exists("DocType", parent):
			continue
		for role_name in (*ALL_YARN_ROLES, ROLE_PRODUCTION_MANAGER):
			if not frappe.db.exists("Role", role_name):
				continue
			if frappe.db.exists("Custom DocPerm", {"parent": parent, "role": role_name, "permlevel": 0}):
				continue
			if not frappe.db.exists("Custom DocPerm", {"parent": parent}) and frappe.db.exists(
				"DocPerm", {"parent": parent, "role": role_name, "permlevel": 0}
			):
				continue
			add_permission(parent, role_name, permlevel=0, ptype="read")


def ensure_seed_fiber_standards() -> None:
	if not frappe.db.exists("DocType", "Yarn Fiber Standard"):
		return
	for item in DEFAULT_FIBER_STANDARDS:
		if not frappe.db.exists("Yarn Fiber Standard", item["fiber_name"]):
			frappe.get_doc(
				{
					"doctype": "Yarn Fiber Standard",
					**item,
					"standard_moisture_pct": regain_to_moisture_content(item["official_regain_pct"]),
					"is_active": 1,
				}
			).insert(ignore_permissions=True)


def ensure_seed_yarn_defects() -> None:
	if not frappe.db.exists("DocType", "Yarn Defect"):
		return
	for item in DEFAULT_YARN_DEFECTS:
		if not frappe.db.exists("Yarn Defect", item["defect_code"]):
			frappe.get_doc({"doctype": "Yarn Defect", **item, "is_active": 1}).insert(ignore_permissions=True)


def ensure_seed_shelf_locations() -> None:
	if not frappe.db.exists("DocType", "Yarn Shelf Location"):
		return
	for item in (*DEFAULT_YARN_SHELF_LOCATIONS, DEFAULT_DEFECTIVE_YARN_LOCATION):
		if not frappe.db.exists("Yarn Shelf Location", item["location_code"]):
			frappe.get_doc({"doctype": "Yarn Shelf Location", **item, "is_active": 1}).insert(ignore_permissions=True)


def ensure_translations() -> None:
	if not frappe.db.exists("DocType", "Translation"):
		return
	for source_text, translated_text in ZH_TRANSLATIONS.items():
		if not frappe.db.get_value("Translation", {"language": "zh", "source_text": source_text}, "name"):
			frappe.get_doc(
				{
					"doctype": "Translation",
					"language": "zh",
					"source_text": source_text,
					"translated_text": translated_text,
				}
			).insert(ignore_permissions=True)


def ensure_default_print_format() -> None:
	if not frappe.db.exists("DocType", "Property Setter") or not frappe.db.exists("Print Format", DEFAULT_PRINT_FORMAT):
		return
	ps_name = "Yarn Shade Lot Card-main-default_print_format"
	if not frappe.db.exists("Property Setter", ps_name):
		frappe.get_doc(
			{
				"doctype": "Property Setter",
				"doctype_or_field": "DocType",
				"doc_type": "Yarn Shade Lot Card",
				"property": "default_print_format",
				"property_type": "Data",
				"value": DEFAULT_PRINT_FORMAT,
			}
		).insert(ignore_permissions=True)


def ensure_workspace() -> None:
	if not frappe.db.exists("DocType", "Workspace"):
		return
	shortcuts = [
		{"type": "Page", "link_to": "yarn-dashboard", "label": "纱线看板 (2D货架)", "color": "Blue"},
		{"type": "DocType", "link_to": "Yarn Receipt", "label": "纱线接收", "doc_view": "List", "color": "Green"},
		{"type": "DocType", "link_to": "Yarn Record", "label": "纱线记录台账", "doc_view": "List", "color": "Cyan"},
		{"type": "DocType", "link_to": "Yarn Quality Inspection", "label": "纱线质检 (AQL 2.5)", "doc_view": "List", "color": "Green"},
		{"type": "DocType", "link_to": "Yarn Shade Lot Card", "label": "缸差对色表", "doc_view": "List", "color": "Purple"},
		{"type": "DocType", "link_to": "Yarn Issue", "label": "纱线出库", "doc_view": "List", "color": "Blue"},
		{"type": "DocType", "link_to": "Yarn Return", "label": "纱线退仓", "doc_view": "List", "color": "Red"},
		{"type": "DocType", "link_to": "Yarn Top-up Request", "label": "补纱申请", "doc_view": "List", "color": "Yellow"},
		{"type": "DocType", "link_to": "Yarn Fiber Standard", "label": "成分回潮与缩率标准", "doc_view": "List", "color": "Orange"},
		{"type": "DocType", "link_to": "Yarn Shelf Location", "label": "纱线货架位置", "doc_view": "List", "color": "Grey"},
	]
	content = [
		{"id": f"yarn-ws-{idx}", "type": "shortcut", "data": {"shortcut_name": s["label"], "col": 4}}
		for idx, s in enumerate(shortcuts)
	]

	if frappe.db.exists("Workspace", WORKSPACE_NAME):
		ws = frappe.get_doc("Workspace", WORKSPACE_NAME)
	else:
		ws = frappe.new_doc("Workspace")
		ws.label = WORKSPACE_NAME
	ws.label = WORKSPACE_NAME
	ws.title = "纱线管理"
	ws.module = WORKSPACE_NAME
	ws.icon = "layers"
	ws.public = 1
	ws.set("shortcuts", shortcuts)
	ws.content = json.dumps(content, ensure_ascii=False)
	frappe.flags.in_patch = True
	try:
		if ws.is_new():
			ws.insert(ignore_permissions=True)
		else:
			ws.save(ignore_permissions=True)
	finally:
		frappe.flags.in_patch = False


def ensure_manufacturing_custom_sidebar() -> None:
	if not (frappe.db.exists("DocType", "Custom Sidebar") and frappe.db.exists("Module Def", "Manufacturing")):
		return
	existing_name = frappe.db.exists("Custom Sidebar", {"module": "Manufacturing", "user": ["in", ["", None]]})
	cs = (
		frappe.get_doc("Custom Sidebar", existing_name)
		if existing_name
		else frappe.new_doc("Custom Sidebar").update({"module": "Manufacturing", "user": ""})
	)
	target_items = (
		{"label": "纱线看板", "link_type": "Page", "link_to": "yarn-dashboard", "icon": "layers"},
		{"label": "纱线记录", "link_type": "DocType", "link_to": "Yarn Record", "icon": "list"},
	)
	changed = False
	for spec in target_items:
		found = False
		for row in cs.sidebar_items:
			if row.link_type == spec["link_type"] and row.link_to == spec["link_to"]:
				found = True
				if row.label != spec["label"] or row.icon != spec["icon"]:
					row.label = spec["label"]
					row.icon = spec["icon"]
					changed = True
		if not found:
			cs.append(
				"sidebar_items",
				{
					"type": "Link",
					"label": spec["label"],
					"link_type": spec["link_type"],
					"link_to": spec["link_to"],
					"icon": spec["icon"],
					"added": 1,
				},
			)
			changed = True
	if changed:
		cs.save(ignore_permissions=True)


def ensure_desktop_icon() -> None:
	if not frappe.db.exists("DocType", "Desktop Icon"):
		return
	desired = {
		"label": WORKSPACE_NAME,
		"icon_type": "Link",
		"link_type": "Workspace Sidebar",
		"link_to": WORKSPACE_NAME,
		"link": "",
		"app": "yarn_management",
		"icon": "layers",
		"bg_color": "blue",
		"hidden": 0,
		"standard": 0,
	}
	existing_name = frappe.db.exists("Desktop Icon", WORKSPACE_NAME) or frappe.db.exists(
		"Desktop Icon", {"label": WORKSPACE_NAME}
	)
	if existing_name:
		di = frappe.get_doc("Desktop Icon", existing_name)
		changed = False
		for fieldname, value in desired.items():
			if (di.get(fieldname) or "") != value if fieldname == "link" else di.get(fieldname) != value:
				di.set(fieldname, value)
				changed = True
		if changed:
			di.flags.ignore_links = True
			di.save(ignore_permissions=True)
	else:
		di = frappe.new_doc("Desktop Icon")
		di.update(desired)
		di.insert(ignore_permissions=True, ignore_links=True)


def setup_yarn_management() -> None:
	ensure_roles()
	ensure_role_profiles()
	ensure_master_link_permissions()
	ensure_seed_fiber_standards()
	ensure_seed_yarn_defects()
	ensure_seed_shelf_locations()
	ensure_translations()
	ensure_default_print_format()
	ensure_workspace()
	ensure_manufacturing_custom_sidebar()
	ensure_desktop_icon()
	frappe.clear_cache()


def after_install() -> None:
	setup_yarn_management()


def after_migrate() -> None:
	setup_yarn_management()
