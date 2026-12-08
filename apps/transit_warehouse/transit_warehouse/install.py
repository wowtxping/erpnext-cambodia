"""Idempotent install / migrate hooks for transit_warehouse."""

import json

import frappe

from transit_warehouse.domain.rules import ALL_ROLES, ALL_TRANSIT_ROLES, DEFAULT_PROCESSES, ROLE_PROFILE_MAP

WORKSPACE_NAME = "Transit Warehouse"
WORKSPACE_TITLE = "中转仓"
PAGE = "transit-home"
STATS_PAGE = "transit-stats"

ZH_TRANSLATIONS = {
	"Transit Warehouse": "中转仓",
	"Transit Dispatch": "外发单（每条）",
	"Transit Dispatch Item": "外发细数",
	"Transit Receipt": "收货单",
	"Transit Receipt Item": "收货细数",
	"Transit Process": "工序",
	"Transit Shipment": "发货单（每车）",
	"Transit Shipment Item": "发货单明细",
	"Transit Factory": "分厂",
	"Transit Factory Group": "分厂组别",
	"Transit Factory Member": "分厂收货员",
	"Transit Factory Receiver": "中转仓-分厂收货员",
	"Transit Warehouse Manager": "中转仓-主管",
	"Transit Warehouse User": "中转仓-收发员",
	PAGE: "中转仓",
	STATS_PAGE: "中转仓数据看板",
}


def ensure_roles():
	for role_name in ALL_ROLES:
		if not frappe.db.exists("Role", role_name):
			frappe.get_doc({"doctype": "Role", "role_name": role_name, "desk_access": 1}).insert(ignore_permissions=True)


def ensure_role_profiles():
	if not frappe.db.exists("DocType", "Role Profile"):
		return
	for role_name, profile_name in ROLE_PROFILE_MAP.items():
		if frappe.db.exists("Role Profile", profile_name):
			continue
		rp = frappe.new_doc("Role Profile")
		rp.role_profile = profile_name
		rp.set("roles", [{"role": role_name}])
		rp.insert(ignore_permissions=True)


def ensure_order_read_permission():
	"""收发员 must be able to search 生产单 (Link + get_list) without other roles."""
	from frappe.permissions import add_permission

	if not frappe.db.exists("DocType", "Production Order"):
		return
	for role_name in ALL_TRANSIT_ROLES:
		if frappe.db.exists("Custom DocPerm", {"parent": "Production Order", "role": role_name, "permlevel": 0}):
			continue
		if not frappe.db.exists("Custom DocPerm", {"parent": "Production Order"}) and frappe.db.exists(
			"DocPerm", {"parent": "Production Order", "role": role_name, "permlevel": 0}
		):
			continue
		add_permission("Production Order", role_name, 0)


def sync_finishing_processes():
	"""后整工序 = FINISHING_PROCESSES（启用、按清单排序）；别的后整工序停用（不删，旧外发单还链着）。"""
	from transit_warehouse.domain.rules import FINISHING_PROCESSES, STAGE_FINISHING

	base = (len(DEFAULT_PROCESSES) - len(FINISHING_PROCESSES)) * 10
	for idx, name in enumerate(FINISHING_PROCESSES, 1):
		values = {"stage": STAGE_FINISHING, "enabled": 1, "sort_order": base + idx * 10}
		if frappe.db.exists("Transit Process", name):
			frappe.db.set_value("Transit Process", name, values, update_modified=False)
		else:
			frappe.get_doc(dict(values, doctype="Transit Process", process_name=name)).insert(ignore_permissions=True)
	for name in frappe.get_all("Transit Process", filters={"stage": STAGE_FINISHING, "enabled": 1}, pluck="name"):
		if name not in FINISHING_PROCESSES:
			frappe.db.set_value("Transit Process", name, "enabled", 0, update_modified=False)


def sync_linking_processes():
	"""缝盘工序 = LINKING_PROCESSES：没有的新建，有的启用并按清单排序。
	区域为空（通用）的保持通用，别的区域改成缝盘。不停用清单外的缝盘工序（用户自己加的照留）。"""
	from transit_warehouse.domain.rules import LINKING_PROCESSES, STAGE_LINKING

	base = 10  # 织片 = 10
	for idx, name in enumerate(LINKING_PROCESSES, 1):
		values = {"enabled": 1, "sort_order": base + idx * 10}
		if frappe.db.exists("Transit Process", name):
			if frappe.db.get_value("Transit Process", name, "stage"):
				values["stage"] = STAGE_LINKING
			frappe.db.set_value("Transit Process", name, values, update_modified=False)
		else:
			frappe.get_doc(dict(values, doctype="Transit Process", process_name=name, stage=STAGE_LINKING)).insert(
				ignore_permissions=True
			)


def ensure_seed_processes():
	for idx, (name, stage) in enumerate(DEFAULT_PROCESSES, 1):
		if frappe.db.exists("Transit Process", name):
			continue
		frappe.get_doc({
			"doctype": "Transit Process", "process_name": name, "stage": stage, "enabled": 1, "sort_order": idx * 10,
		}).insert(ignore_permissions=True)


def ensure_translations():
	if not frappe.db.exists("DocType", "Translation"):
		return
	for source, target in ZH_TRANSLATIONS.items():
		existing = frappe.db.get_value("Translation", {"language": "zh", "source_text": source}, ["name", "translated_text"])
		if existing:
			if existing[1] != target:
				frappe.db.set_value("Translation", existing[0], "translated_text", target)
			continue
		frappe.get_doc({
			"doctype": "Translation", "language": "zh", "source_text": source, "translated_text": target,
		}).insert(ignore_permissions=True)


def ensure_workspace():
	if not frappe.db.exists("DocType", "Workspace"):
		return
	shortcuts = [
		{"type": "Page", "link_to": PAGE, "label": "中转仓（发货 / 收货）", "color": "Blue"},
		{"type": "Page", "link_to": STATS_PAGE, "label": "中转仓数据看板", "color": "Green"},
		{"type": "DocType", "link_to": "Transit Shipment", "label": "发货单（每车）", "doc_view": "List", "color": "Purple"},
		{"type": "DocType", "link_to": "Transit Dispatch", "label": "外发单（每条）", "doc_view": "List", "color": "Orange"},
		{"type": "DocType", "link_to": "Transit Receipt", "label": "收货单", "doc_view": "List", "color": "Green"},
		{"type": "DocType", "link_to": "Transit Factory", "label": "分厂", "doc_view": "List", "color": "Cyan"},
		{"type": "DocType", "link_to": "Transit Process", "label": "工序", "doc_view": "List", "color": "Grey"},
	]
	content = [
		{"id": "tw-ws-{}".format(idx), "type": "shortcut", "data": {"shortcut_name": s["label"], "col": 3}}
		for idx, s in enumerate(shortcuts)
	]
	exists = frappe.db.exists("Workspace", WORKSPACE_NAME)
	ws = frappe.get_doc("Workspace", WORKSPACE_NAME) if exists else frappe.new_doc("Workspace")
	ws.label = WORKSPACE_NAME
	ws.title = WORKSPACE_TITLE
	ws.module = WORKSPACE_NAME
	ws.icon = "truck"
	ws.public = 1
	ws.set("shortcuts", shortcuts)
	ws.content = json.dumps(content, ensure_ascii=False)
	frappe.flags.in_patch = True
	try:
		if exists:
			ws.save(ignore_permissions=True)
		else:
			ws.insert(ignore_permissions=True)
	finally:
		frappe.flags.in_patch = False


def _desktop_bg_color(preferred):
	"""Desktop Icon.bg_color is a Select whose options shrank in ERPNext 16
	(只有 gray / blue)。按站点实际的 options 取一个合法值，别写死橙色——
	否则每次 migrate 的 after_migrate 都会抛 ValidationError 并留下 Error Log。"""
	field = frappe.get_meta("Desktop Icon").get_field("bg_color")
	allowed = [o.strip() for o in (field.options or "").split("\n") if o.strip()]
	if preferred in allowed:
		return preferred
	return "gray" if "gray" in allowed else (allowed[0] if allowed else "")


def ensure_desktop_icon():
	if not frappe.db.exists("DocType", "Desktop Icon"):
		return
	desired = {
		"label": WORKSPACE_NAME,
		"icon_type": "Link",
		"link_type": "Workspace Sidebar",
		"link_to": WORKSPACE_NAME,
		"link": "",
		"app": "transit_warehouse",
		"icon": "truck",
		"hidden": 0,
		"standard": 0,
	}
	bg_color = _desktop_bg_color("orange")
	if bg_color:
		desired["bg_color"] = bg_color
	existing = frappe.db.exists("Desktop Icon", WORKSPACE_NAME) or frappe.db.exists("Desktop Icon", {"label": WORKSPACE_NAME})
	if existing:
		di = frappe.get_doc("Desktop Icon", existing)
		changed = False
		for field, value in desired.items():
			if (di.get(field) or "") != (value or ""):
				di.set(field, value)
				changed = True
		if changed:
			di.flags.ignore_links = True
			di.save(ignore_permissions=True)
	else:
		di = frappe.new_doc("Desktop Icon")
		di.update(desired)
		di.insert(ignore_permissions=True, ignore_links=True)


def _safe(step):
	try:
		step()
	except Exception:
		frappe.log_error(title="transit_warehouse setup: {}".format(step.__name__))


def setup():
	ensure_roles()
	ensure_role_profiles()
	ensure_order_read_permission()
	ensure_seed_processes()
	ensure_translations()
	_safe(ensure_workspace)
	_safe(ensure_desktop_icon)
	frappe.clear_cache()


def after_install():
	setup()


def after_migrate():
	setup()
