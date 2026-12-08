"""Idempotent installation and migration hooks for accessories_management."""

from __future__ import annotations

import json

import frappe

from accessories_management.domain.constants import (
	ALL_ACCESSORY_ROLES,
	DEFAULT_ACCESSORY_DEFECTS,
	DEFAULT_ACCESSORY_TYPES,
	DEFAULT_DEFECTIVE_CABINET,
	DEFAULT_SHELF_LOCATIONS,
	DEFAULT_SIZE_RUNS,
	DEFAULT_TYPE_POLICIES,
	ROLE_PROFILE_MAP,
	SHARED_LABEL_TYPE_CODES,
)

WORKSPACE_NAME = "Accessories Management"
DEFAULT_PRINT_FORMAT = "Accessory Trim Card A4"

ZH_TRANSLATIONS = {
	"Accessories Management": "辅料管理",
	"Accessory Type": "辅料类型",
	"Accessory Size Run": "辅料分码方案",
	"Accessory Size Run Item": "分码明细",
	"Accessory Defect": "辅料疵点代码",
	"Accessory Shelf Location": "辅料货架位置",
	"Accessory Receipt": "辅料接收单",
	"Accessory Receipt Item": "辅料接收明细",
	"Accessory Record": "辅料记录",
	"Accessory Quality Inspection": "辅料质检单",
	"Accessory Defect Log": "辅料疵点记录",
	"Accessory Trim Card": "辅料确认卡",
	"Accessory Trim Card Item": "辅料卡明细",
	"Accessory Issue": "辅料出库单",
	"Accessory Issue Item": "辅料出库明细",
	"Accessory Return": "辅料退仓单",
	"Accessory Return Item": "辅料退仓明细",
	"Accessory Defective Record": "不合格辅料记录",
	"Accessory Style Status": "款号辅料来齐状态",
	"accessories-defective": "不合格辅料记录",
	"accessories-records": "辅料记录(按款号)",
	"accessories-qc": "辅料质检(按款号)",
	"Accessory Trim Card A4": "辅料确认卡 A4",
	"Accessories Warehouse Supervisor": "辅料管理-仓库主管",
	"Accessories QC": "辅料管理-仓库QC",
	"Accessories QA": "辅料管理-QA审核",
	"Accessories Workshop User": "辅料管理-车间领退料",
	"Accessories Viewer": "辅料管理-只读查看",
}


def ensure_roles() -> None:
	for role_name in ALL_ACCESSORY_ROLES:
		if not frappe.db.exists("Role", role_name):
			frappe.get_doc(
				{
					"doctype": "Role",
					"role_name": role_name,
					"desk_access": 1,
				}
			).insert(ignore_permissions=True)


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
		for role_name in ALL_ACCESSORY_ROLES:
			if frappe.db.exists("Custom DocPerm", {"parent": parent, "role": role_name, "permlevel": 0}):
				continue
			if not frappe.db.exists("Custom DocPerm", {"parent": parent}) and frappe.db.exists(
				"DocPerm", {"parent": parent, "role": role_name, "permlevel": 0}
			):
				continue
			add_permission(parent, role_name, permlevel=0, ptype="read")


def ensure_seed_accessory_types() -> None:
	if not frappe.db.exists("DocType", "Accessory Type"):
		return
	for item in DEFAULT_ACCESSORY_TYPES:
		if not frappe.db.exists("Accessory Type", item["type_name"]):
			policy, is_shared = DEFAULT_TYPE_POLICIES.get(item["type_code"], ("不分码", 0))
			if item["type_code"] in SHARED_LABEL_TYPE_CODES:
				is_shared = 1
			frappe.get_doc(
				{
					"doctype": "Accessory Type",
					**item,
					"size_split_policy": policy,
					"is_shared": is_shared,
					"is_active": 1,
				}
			).insert(ignore_permissions=True)


def ensure_seed_size_runs() -> None:
	if not frappe.db.exists("DocType", "Accessory Size Run"):
		return
	for item in DEFAULT_SIZE_RUNS:
		if frappe.db.exists("Accessory Size Run", item["run_name"]):
			continue
		doc = frappe.get_doc(
			{
				"doctype": "Accessory Size Run",
				"run_name": item["run_name"],
				"size_system": item["size_system"],
				"applies_to": item["applies_to"],
				"is_active": 1,
				"sizes": [
					{"size": size, "sort_order": idx * 10}
					for idx, size in enumerate(item["sizes"], start=1)
				],
			}
		)
		doc.insert(ignore_permissions=True)


def ensure_type_policies() -> None:
	if not frappe.db.exists("DocType", "Accessory Type"):
		return
	for type_code, (policy, is_shared) in DEFAULT_TYPE_POLICIES.items():
		name = frappe.db.get_value("Accessory Type", {"type_code": type_code}, "name")
		if not name:
			continue
		current = frappe.db.get_value("Accessory Type", name, ["size_split_policy", "is_shared"], as_dict=True)
		# Only backfill untouched records; never overwrite an operator's policy on migrate.
		if (current or {}).get("size_split_policy"):
			continue
		frappe.db.set_value(
			"Accessory Type",
			name,
			{"size_split_policy": policy, "is_shared": is_shared},
			update_modified=False,
		)


def ensure_seed_accessory_defects() -> None:
	if not frappe.db.exists("DocType", "Accessory Defect"):
		return
	for item in DEFAULT_ACCESSORY_DEFECTS:
		if not frappe.db.exists("Accessory Defect", item["defect_code"]):
			frappe.get_doc(
				{
					"doctype": "Accessory Defect",
					**item,
					"is_active": 1,
				}
			).insert(ignore_permissions=True)
		elif item.get("defect_name_km"):
			cur_km = frappe.db.get_value("Accessory Defect", item["defect_code"], "defect_name_km")
			if not (cur_km or "").strip():
				frappe.db.set_value(
					"Accessory Defect",
					item["defect_code"],
					"defect_name_km",
					item["defect_name_km"],
					update_modified=False,
				)


def ensure_seed_shelf_locations() -> None:
	if not frappe.db.exists("DocType", "Accessory Shelf Location"):
		return
	for item in (*DEFAULT_SHELF_LOCATIONS, DEFAULT_DEFECTIVE_CABINET):
		if not frappe.db.exists("Accessory Shelf Location", item["location_code"]):
			frappe.get_doc(
				{
					"doctype": "Accessory Shelf Location",
					**item,
					"is_active": 1,
				}
			).insert(ignore_permissions=True)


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
	ps_name = "Accessory Trim Card-main-default_print_format"
	if not frappe.db.exists("Property Setter", ps_name):
		frappe.get_doc(
			{
				"doctype": "Property Setter",
				"doctype_or_field": "DocType",
				"doc_type": "Accessory Trim Card",
				"property": "default_print_format",
				"property_type": "Data",
				"value": DEFAULT_PRINT_FORMAT,
			}
		).insert(ignore_permissions=True)


def ensure_workspace() -> None:
	if not frappe.db.exists("DocType", "Workspace"):
		return

	shortcuts = [
		{"type": "Page", "link_to": "accessories-dashboard", "label": "辅料看板 (2D货架)", "color": "Blue"},
		{"type": "DocType", "link_to": "Accessory Receipt", "label": "辅料接收", "doc_view": "List", "color": "Green"},
		{"type": "Page", "link_to": "accessories-records", "label": "辅料记录 (按款号)", "color": "Cyan"},
		{"type": "Page", "link_to": "accessories-qc", "label": "辅料质检 (分款号AQL)", "color": "Orange"},
		{"type": "DocType", "link_to": "Accessory Trim Card", "label": "辅料确认卡", "doc_view": "List", "color": "Purple"},
		{"type": "DocType", "link_to": "Accessory Issue", "label": "辅料出库", "doc_view": "List", "color": "Blue"},
		{"type": "DocType", "link_to": "Accessory Return", "label": "辅料退仓", "doc_view": "List", "color": "Red"},
		{"type": "Page", "link_to": "accessories-defective", "label": "不合格辅料记录", "color": "Red"},
		{"type": "DocType", "link_to": "Accessory Shelf Location", "label": "货架位置管理", "doc_view": "List", "color": "Grey"},
		{"type": "DocType", "link_to": "Accessory Size Run", "label": "分码规则", "doc_view": "List", "color": "Teal"},
	]
	content = [
		{"id": f"acc-ws-{idx}", "type": "shortcut", "data": {"shortcut_name": s["label"], "col": 4}}
		for idx, s in enumerate(shortcuts)
	]

	if frappe.db.exists("Workspace", WORKSPACE_NAME):
		ws = frappe.get_doc("Workspace", WORKSPACE_NAME)
		ws.label = WORKSPACE_NAME
		ws.title = "辅料管理"
		ws.module = WORKSPACE_NAME
		ws.icon = "package"
		ws.public = 1
		ws.set("shortcuts", shortcuts)
		ws.content = json.dumps(content, ensure_ascii=False)
		frappe.flags.in_patch = True
		try:
			ws.save(ignore_permissions=True)
		finally:
			frappe.flags.in_patch = False
	else:
		ws = frappe.new_doc("Workspace")
		ws.label = WORKSPACE_NAME
		ws.title = "辅料管理"
		ws.module = WORKSPACE_NAME
		ws.icon = "package"
		ws.public = 1
		ws.set("shortcuts", shortcuts)
		ws.content = json.dumps(content, ensure_ascii=False)
		frappe.flags.in_patch = True
		try:
			ws.insert(ignore_permissions=True)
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
		{"label": "辅料看板", "link_type": "Page", "link_to": "accessories-dashboard", "icon": "package"},
		{"label": "不合格辅料记录", "link_type": "Page", "link_to": "accessories-defective", "icon": "alert-triangle"},
		{"label": "辅料记录", "link_type": "Page", "link_to": "accessories-records", "icon": "list"},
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
		"app": "accessories_management",
		"icon": "package",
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


def setup_accessories_management() -> None:
	ensure_roles()
	ensure_role_profiles()
	ensure_master_link_permissions()
	ensure_seed_accessory_types()
	ensure_type_policies()
	ensure_seed_size_runs()
	ensure_seed_accessory_defects()
	ensure_seed_shelf_locations()
	ensure_translations()
	ensure_default_print_format()
	ensure_workspace()
	ensure_manufacturing_custom_sidebar()
	ensure_desktop_icon()
	frappe.clear_cache()


def after_install() -> None:
	setup_accessories_management()


def after_migrate() -> None:
	setup_accessories_management()
