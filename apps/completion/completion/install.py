"""Idempotent installation and migration hooks for the completion app."""

from __future__ import annotations

import json

import frappe

from completion.domain.workflow import ALL_COMPLETION_ROLES

TARGET_WORKSPACES = ("Manufacturing", "缝盘主管")
SHORTCUT_LABEL = "生产完工单"
SHORTCUT_DOCTYPE = "Completion Order"
PIECE_RATE_SHORTCUT_LABEL = "计件单价审批"
PIECE_COST_SHORTCUT_LABEL = "生产计件成本"
DEFAULT_PRINT_FORMAT = "Completion Order A4"

ZH_TRANSLATIONS = {
	"Completion": "完工单管理",
	"Completion Order": "生产完工单",
	"Completion Order Stage": "生产完工单部门明细",
	"Completion Knitting Supervisor": "完工单-织机主管",
	"Completion Panel Check Supervisor": "完工单-查片主管",
	"Completion Linking Supervisor": "完工单-缝挑主管",
	"Completion Washing Supervisor": "完工单-洗水主管",
	"Completion Label Supervisor": "完工单-车唛主管",
	"Completion Mending Supervisor": "完工单-查补主管",
	"Completion Pressing Supervisor": "完工单-烫衣主管",
	"Completion Packing Supervisor": "完工单-包装主管",
	"Completion Manager": "完工单-审批经理",
	"Completion Viewer": "完工单-只读查看",
}


def ensure_roles() -> None:
	for role_name in ALL_COMPLETION_ROLES:
		if not frappe.db.exists("Role", role_name):
			frappe.get_doc(
				{
					"doctype": "Role",
					"role_name": role_name,
					"desk_access": 1,
				}
			).insert(ignore_permissions=True)


def ensure_role_profiles() -> None:
	"""Idempotently create 10 single-role Completion Role Profiles matching Chinese labels."""
	if not frappe.db.exists("DocType", "Role Profile"):
		return
	for role_name in ALL_COMPLETION_ROLES:
		profile_name = ZH_TRANSLATIONS.get(role_name)
		if not profile_name or not frappe.db.exists("Role", role_name):
			continue
		if frappe.db.exists("Role Profile", profile_name):
			rp = frappe.get_doc("Role Profile", profile_name)
			current_roles = [r.role for r in (rp.roles or [])]
			if rp.role_profile != profile_name or current_roles != [role_name]:
				rp.role_profile = profile_name
				rp.set("roles", [{"role": role_name}])
				rp.save(ignore_permissions=True)
		else:
			rp = frappe.new_doc("Role Profile")
			rp.role_profile = profile_name
			rp.set("roles", [{"role": role_name}])
			rp.insert(ignore_permissions=True)


def ensure_production_order_read_permissions() -> None:
	"""Allow all Completion roles to read Production Order & Customer master links."""
	from frappe.permissions import add_permission

	for parent in ("Production Order", "Customer"):
		if not frappe.db.exists("DocType", parent):
			continue
		for role_name in ALL_COMPLETION_ROLES:
			if frappe.db.exists("Custom DocPerm", {"parent": parent, "role": role_name, "permlevel": 0}):
				continue
			if not frappe.db.exists("Custom DocPerm", {"parent": parent}) and frappe.db.exists(
				"DocPerm", {"parent": parent, "role": role_name, "permlevel": 0}
			):
				continue
			add_permission(parent, role_name, permlevel=0, ptype="read")


def ensure_translations() -> None:
	if not frappe.db.exists("DocType", "Translation"):
		return
	for source_text, translated_text in ZH_TRANSLATIONS.items():
		existing = frappe.db.get_value(
			"Translation",
			{"language": "zh", "source_text": source_text},
			"name",
		)
		if not existing:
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
	ps_name = f"{SHORTCUT_DOCTYPE}-main-default_print_format"
	if not frappe.db.exists("Property Setter", ps_name):
		frappe.get_doc(
			{
				"doctype": "Property Setter",
				"doctype_or_field": "DocType",
				"doc_type": SHORTCUT_DOCTYPE,
				"property": "default_print_format",
				"property_type": "Data",
				"value": DEFAULT_PRINT_FORMAT,
			}
		).insert(ignore_permissions=True)


def _shortcut_row_to_dict(row) -> dict:
	fields = (
		"label",
		"type",
		"link_to",
		"doc_view",
		"color",
		"url",
		"stats_filter",
		"format",
		"icon",
		"kanban_board",
		"report_ref_doctype",
		"restrict_to_domain",
	)
	return {k: row.get(k) for k in fields if row.get(k) not in (None, "")}


def _find_block_insert_index(blocks: list[dict], anchor_labels: tuple[str, ...], fallback_after_onboarding: bool) -> int:
	for anchor in anchor_labels:
		for idx, block in enumerate(blocks):
			if block.get("type") == "shortcut" and block.get("data", {}).get("shortcut_name") == anchor:
				return idx + 1
	if fallback_after_onboarding:
		return 1 if blocks and blocks[0].get("type") == "onboarding" else 0
	return len(blocks)


def _find_shortcut_insert_index(rows: list[dict], anchor_labels: tuple[str, ...]) -> int:
	for anchor in anchor_labels:
		for idx, row in enumerate(rows):
			if row.get("label") == anchor:
				return idx + 1
	return len(rows)


def ensure_workspace_shortcuts() -> None:
	"""Idempotently place Completion Order shortcut on Manufacturing and 缝盘主管."""
	workspace_specs = {
		"缝盘主管": {
			"anchors": (PIECE_RATE_SHORTCUT_LABEL,),
			"col": 6,
			"fallback_top": False,
		},
		"Manufacturing": {
			"anchors": (PIECE_COST_SHORTCUT_LABEL, PIECE_RATE_SHORTCUT_LABEL),
			"col": 4,
			"fallback_top": True,
		},
	}

	completion_shortcut = {
		"type": "DocType",
		"link_to": SHORTCUT_DOCTYPE,
		"label": SHORTCUT_LABEL,
		"doc_view": "List",
		"color": "Green",
	}

	for ws_name in TARGET_WORKSPACES:
		if not frappe.db.exists("Workspace", ws_name):
			continue
		ws = frappe.get_doc("Workspace", ws_name)
		spec = workspace_specs[ws_name]
		anchors = spec["anchors"]

		existing_sig = [
			(s.type, s.link_to, s.label, s.doc_view, s.color)
			for s in ws.shortcuts
		]
		reordered_rows = [
			_shortcut_row_to_dict(s)
			for s in ws.shortcuts
			if (s.type, s.link_to) != ("DocType", SHORTCUT_DOCTYPE)
		]
		insert_row_at = _find_shortcut_insert_index(reordered_rows, anchors)
		reordered_rows.insert(insert_row_at, dict(completion_shortcut))
		new_sig = [
			(r.get("type"), r.get("link_to"), r.get("label"), r.get("doc_view"), r.get("color"))
			for r in reordered_rows
		]

		changed = False
		if new_sig != existing_sig:
			ws.set("shortcuts", reordered_rows)
			changed = True

		original_blocks = json.loads(ws.content or "[]")
		existing_block_id = None
		filtered_blocks = []
		for block in original_blocks:
			is_completion_block = (
				block.get("type") == "shortcut"
				and block.get("data", {}).get("shortcut_name") == SHORTCUT_LABEL
			)
			if is_completion_block:
				if existing_block_id is None:
					existing_block_id = block.get("id")
				continue
			filtered_blocks.append(block)

		insert_block_at = _find_block_insert_index(
			filtered_blocks,
			anchors,
			fallback_after_onboarding=spec["fallback_top"],
		)
		filtered_blocks.insert(
			insert_block_at,
			{
				"id": existing_block_id or f"completion-shortcut-{ws_name}",
				"type": "shortcut",
				"data": {"shortcut_name": SHORTCUT_LABEL, "col": spec["col"]},
			},
		)

		if filtered_blocks != original_blocks:
			ws.content = json.dumps(filtered_blocks, ensure_ascii=False)
			changed = True

		if changed:
			frappe.flags.in_patch = True
			try:
				ws.save(ignore_permissions=True)
			finally:
				frappe.flags.in_patch = False


def ensure_manufacturing_custom_sidebar() -> None:
	"""Idempotently add Completion Order to Manufacturing v16 Custom Sidebar."""
	if not (frappe.db.exists("DocType", "Custom Sidebar") and frappe.db.exists("Module Def", "Manufacturing")):
		return

	existing_name = frappe.db.exists("Custom Sidebar", {"module": "Manufacturing", "user": ["in", ["", None]]})
	cs = (
		frappe.get_doc("Custom Sidebar", existing_name)
		if existing_name
		else frappe.new_doc("Custom Sidebar").update({"module": "Manufacturing", "user": ""})
	)

	changed = False
	found = False
	for row in cs.sidebar_items:
		if row.link_type == "DocType" and row.link_to == SHORTCUT_DOCTYPE:
			found = True
			if row.label != SHORTCUT_LABEL or row.icon != "check":
				row.label = SHORTCUT_LABEL
				row.icon = "check"
				changed = True

	if not found:
		cs.append(
			"sidebar_items",
			{
				"type": "Link",
				"label": SHORTCUT_LABEL,
				"link_type": "DocType",
				"link_to": SHORTCUT_DOCTYPE,
				"icon": "check",
				"added": 1,
			},
		)
		changed = True

	if changed:
		cs.save(ignore_permissions=True)


def ensure_desktop_icon() -> None:
	"""Idempotently ensure a Desktop Icon entry for direct mobile home access."""
	if not frappe.db.exists("DocType", "Desktop Icon"):
		return

	if frappe.db.exists("Desktop Icon", SHORTCUT_LABEL):
		frappe.delete_doc("Desktop Icon", SHORTCUT_LABEL, ignore_permissions=True)

	icon_label = "Completion"
	desired = {
		"label": icon_label,
		"icon_type": "Link",
		"link_type": "Workspace Sidebar",
		"link_to": "Completion",
		"link": "",
		"app": "completion",
		"icon": "clipboard-check",
		"bg_color": "blue",
		"hidden": 0,
		"standard": 0,
	}

	existing_name = frappe.db.exists("Desktop Icon", icon_label) or frappe.db.exists(
		"Desktop Icon", {"label": icon_label}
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


def setup_completion() -> None:
	ensure_roles()
	ensure_role_profiles()
	ensure_production_order_read_permissions()
	ensure_translations()
	ensure_default_print_format()
	ensure_workspace_shortcuts()
	ensure_manufacturing_custom_sidebar()
	ensure_desktop_icon()
	frappe.clear_cache()


def after_install() -> None:
	setup_completion()


def after_migrate() -> None:
	setup_completion()
