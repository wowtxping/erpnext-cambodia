"""Idempotent installation and migration hooks for knitwear_piece_rate."""

from __future__ import annotations

import json

import frappe

from knitwear_piece_rate.domain.pricing import (
	COST_ROLE,
	MANAGER_ROLE,
	REQUESTER_ROLE,
	STATE_APPROVED,
	STATE_DRAFT,
	STATE_REJECTED,
	STATE_SUBMITTED,
	SUPERVISOR_ROLE_PROCESS,
)

WORKFLOW_NAME = "Style Piece Rate Approval"

ROLES = (
	*SUPERVISOR_ROLE_PROCESS.keys(),
	MANAGER_ROLE,
	COST_ROLE,
	REQUESTER_ROLE,
)

WORKFLOW_STATES = (
	(STATE_DRAFT, "Inverse"),
	(STATE_SUBMITTED, "Warning"),
	(STATE_APPROVED, "Success"),
	(STATE_REJECTED, "Danger"),
)

WORKFLOW_ACTIONS = ("送审", "批准", "退回")

MANUFACTURING_ENTRIES = (
	("Style Piece Rate Approval", "计件单价审批", "blue"),
	("Production Piece Cost", "生产计件成本", "green"),
)

ZH_TRANSLATIONS = {
	"Style Piece Rate Approval": "计件单价审批",
	"Production Piece Cost": "生产计件成本",
	"Knitwear Piece Rate": "款号计件管理",
}

LEGACY_DEPT_SUPERVISOR_PROFILE = "缝盘主管"
DEPT_SUPERVISOR_PROFILE = "部门主管"
DEPT_SUPERVISOR_ROLES = ("Piece Rate Requester", "QC Inspector")
DEPT_SUPERVISOR_WORKSPACE = "缝盘主管"
# NOTE: user permissions (roles, role profiles, default workspace) are NOT
# written by this app any more. They are maintained by hand in ERPNext
# (User > Roles) and saved by the nightly backup. See the comment in
# ensure_department_supervisor_profile_and_home().
DEPT_SUPERVISOR_SHORTCUTS = (
	{
		"id": "link-sup-start-qc",
		"label": "开始验货",
		"type": "DocType",
		"link_to": "Production Order",
		"doc_view": "List",
		"color": "Green",
	},
	{
		"id": "link-sup-qi",
		"label": "质检单",
		"type": "DocType",
		"link_to": "Quality Inspection",
		"doc_view": "List",
		"color": "Blue",
	},
	{
		"id": "link-sup-piece-rate",
		"label": "计件单价审批",
		"type": "DocType",
		"link_to": "Style Piece Rate Approval",
		"doc_view": "List",
		"color": "Orange",
	},
	{
		"id": "link-sup-meeting",
		"label": "会议记录",
		"type": "Report",
		"link_to": "会议记录 Meeting Minutes",
		"doc_view": "",
		"color": "Purple",
	},
)


def ensure_roles() -> None:
	for role_name in ROLES:
		if not frappe.db.exists("Role", role_name):
			frappe.get_doc(
				{
					"doctype": "Role",
					"role_name": role_name,
					"desk_access": 1,
				}
			).insert(ignore_permissions=True)


def ensure_workflow_masters() -> None:
	for state_name, style in WORKFLOW_STATES:
		if not frappe.db.exists("Workflow State", state_name):
			frappe.get_doc(
				{
					"doctype": "Workflow State",
					"workflow_state_name": state_name,
					"style": style,
				}
			).insert(ignore_permissions=True)

	for action_name in WORKFLOW_ACTIONS:
		if not frappe.db.exists("Workflow Action Master", action_name):
			frappe.get_doc(
				{
					"doctype": "Workflow Action Master",
					"workflow_action_name": action_name,
				}
			).insert(ignore_permissions=True)


def ensure_workflow() -> None:
	if not frappe.db.exists("DocType", "Style Piece Rate Approval"):
		return

	ensure_workflow_masters()

	supervisor_roles = (*SUPERVISOR_ROLE_PROCESS.keys(), REQUESTER_ROLE, "System Manager")
	states = []
	for role in supervisor_roles:
		states.append({"state": STATE_DRAFT, "doc_status": "0", "allow_edit": role})
	states.append({"state": STATE_SUBMITTED, "doc_status": "0", "allow_edit": MANAGER_ROLE})
	states.append({"state": STATE_SUBMITTED, "doc_status": "0", "allow_edit": "System Manager"})
	states.append({"state": STATE_APPROVED, "doc_status": "1", "allow_edit": MANAGER_ROLE})
	for role in supervisor_roles:
		states.append({"state": STATE_REJECTED, "doc_status": "0", "allow_edit": role})

	transitions = []
	for role in supervisor_roles:
		transitions.append(
			{
				"state": STATE_DRAFT,
				"action": "送审",
				"next_state": STATE_SUBMITTED,
				"allowed": role,
				"allow_self_approval": 1,
			}
		)
		transitions.append(
			{
				"state": STATE_REJECTED,
				"action": "送审",
				"next_state": STATE_SUBMITTED,
				"allowed": role,
				"allow_self_approval": 1,
			}
		)
	for role in (MANAGER_ROLE, "System Manager"):
		transitions.append(
			{
				"state": STATE_SUBMITTED,
				"action": "批准",
				"next_state": STATE_APPROVED,
				"allowed": role,
				"allow_self_approval": 1,
			}
		)
		transitions.append(
			{
				"state": STATE_SUBMITTED,
				"action": "退回",
				"next_state": STATE_REJECTED,
				"allowed": role,
				"allow_self_approval": 1,
			}
		)

	if frappe.db.exists("Workflow", WORKFLOW_NAME):
		wf = frappe.get_doc("Workflow", WORKFLOW_NAME)
		wf.set("states", states)
		wf.set("transitions", transitions)
		wf.is_active = 1
		wf.override_status = 0
		wf.send_email_alert = 0
		wf.workflow_state_field = "workflow_state"
		wf.save(ignore_permissions=True)
	else:
		frappe.get_doc(
			{
				"doctype": "Workflow",
				"workflow_name": WORKFLOW_NAME,
				"document_type": "Style Piece Rate Approval",
				"is_active": 1,
				"override_status": 0,
				"send_email_alert": 0,
				"workflow_state_field": "workflow_state",
				"states": states,
				"transitions": transitions,
			}
		).insert(ignore_permissions=True)

	# Migrate any pilot records created under the previous state label "待审批" -> "已提交".
	if frappe.db.table_exists("Style Piece Rate Approval"):
		frappe.db.sql(
			"UPDATE `tabStyle Piece Rate Approval` SET workflow_state = %s WHERE workflow_state = %s",
			(STATE_SUBMITTED, "待审批"),
		)
	if frappe.db.table_exists("Workflow Action"):
		frappe.db.sql(
			"UPDATE `tabWorkflow Action` SET workflow_state = %s WHERE reference_doctype = %s AND workflow_state = %s",
			(STATE_SUBMITTED, "Style Piece Rate Approval", "待审批"),
		)


def ensure_manufacturing_workspace_entries() -> None:
	"""Add the two independent entries to the Manufacturing (生产) workspace and sidebar."""
	if frappe.db.exists("Workspace", "Manufacturing"):
		ws = frappe.get_doc("Workspace", "Manufacturing")
		existing_links = {(s.type, s.link_to) for s in ws.shortcuts}
		blocks = json.loads(ws.content or "[]")
		existing_block_shortcuts = {
			b.get("data", {}).get("shortcut_name")
			for b in blocks
			if b.get("type") == "shortcut"
		}

		added_blocks = []
		if not any(b.get("id") == "piece-rate-header" for b in blocks):
			added_blocks.append(
				{
					"id": "piece-rate-header",
					"type": "header",
					"data": {"text": '<span class="h4"><b>计件单价与成本</b></span>', "col": 12},
				}
			)

		changed = False
		for dt, label, color in MANUFACTURING_ENTRIES:
			if ("DocType", dt) not in existing_links:
				ws.append(
					"shortcuts",
					{
						"type": "DocType",
						"link_to": dt,
						"label": label,
						"doc_view": "List",
						"color": color,
					},
				)
				changed = True
			else:
				for row in ws.shortcuts:
					if row.type == "DocType" and row.link_to == dt and row.label != label:
						old_label = row.label
						row.label = label
						for b in blocks:
							if b.get("type") == "shortcut" and b.get("data", {}).get("shortcut_name") == old_label:
								b["data"]["shortcut_name"] = label
						ws.content = json.dumps(blocks, ensure_ascii=False)
						changed = True
			if label not in {b.get("data", {}).get("shortcut_name") for b in blocks if b.get("type") == "shortcut"}:
				added_blocks.append(
					{
						"id": "piece-rate-" + dt.lower().replace(" ", "-"),
						"type": "shortcut",
						"data": {"shortcut_name": label, "col": 4},
					}
				)
				changed = True

		if len(added_blocks) > 1 or (changed and added_blocks):
			insert_at = 1 if blocks and blocks[0].get("type") == "onboarding" else 0
			blocks[insert_at:insert_at] = added_blocks
			ws.content = json.dumps(blocks, ensure_ascii=False)
			changed = True

		if changed:
			frappe.flags.in_patch = True
			try:
				ws.save(ignore_permissions=True)
			finally:
				frappe.flags.in_patch = False

	# Add the same two independent entries to the v16 Manufacturing module Custom Sidebar layer.
	if frappe.db.exists("DocType", "Custom Sidebar") and frappe.db.exists("Module Def", "Manufacturing"):
		existing_name = frappe.db.exists("Custom Sidebar", {"module": "Manufacturing", "user": ["in", ["", None]]})
		cs = (
			frappe.get_doc("Custom Sidebar", existing_name)
			if existing_name
			else frappe.new_doc("Custom Sidebar").update({"module": "Manufacturing", "user": ""})
		)
		have_targets = {(row.link_type, row.link_to) for row in cs.sidebar_items}
		have_sections = {(row.type, row.label) for row in cs.sidebar_items}
		cs_changed = False

		if ("Section Break", "计件单价与成本") not in have_sections:
			cs.append(
				"sidebar_items",
				{
					"type": "Section Break",
					"label": "计件单价与成本",
					"added": 1,
				},
			)
			cs_changed = True

		for dt, label, _color in MANUFACTURING_ENTRIES:
			if ("DocType", dt) not in have_targets:
				cs.append(
					"sidebar_items",
					{
						"type": "Link",
						"label": label,
						"link_type": "DocType",
						"link_to": dt,
						"icon": "dollar-sign",
						"added": 1,
					},
				)
				cs_changed = True
			else:
				for row in cs.sidebar_items:
					if row.link_type == "DocType" and row.link_to == dt and row.label != label:
						row.label = label
						cs_changed = True

		if cs_changed:
			cs.save(ignore_permissions=True)


def ensure_translations() -> None:
	for src, tgt in ZH_TRANSLATIONS.items():
		existing = frappe.db.get_value("Translation", {"language": "zh", "source_text": src}, "name")
		if existing:
			if frappe.db.get_value("Translation", existing, "translated_text") != tgt:
				frappe.db.set_value("Translation", existing, "translated_text", tgt)
		else:
			frappe.get_doc(
				{
					"doctype": "Translation",
					"language": "zh",
					"source_text": src,
					"translated_text": tgt,
				}
			).insert(ignore_permissions=True)


def ensure_list_view_settings() -> None:
	if not frappe.db.exists("DocType", "List View Settings"):
		return
	if frappe.db.exists("List View Settings", "Style Piece Rate Approval"):
		lvs = frappe.get_doc("List View Settings", "Style Piece Rate Approval")
		if not lvs.allow_edit:
			lvs.allow_edit = 1
			lvs.save(ignore_permissions=True)
	else:
		frappe.get_doc(
			{
				"doctype": "List View Settings",
				"name": "Style Piece Rate Approval",
				"allow_edit": 1,
			}
		).insert(ignore_permissions=True)


def ensure_department_supervisor_profile_and_home() -> None:
	"""Idempotently ensure Role Profile '部门主管' and custom Workspace '缝盘主管'.

	User permissions are NOT assigned here any more — see the note further down.
	"""
	if frappe.db.exists("Role Profile", LEGACY_DEPT_SUPERVISOR_PROFILE) and not frappe.db.exists(
		"Role Profile", DEPT_SUPERVISOR_PROFILE
	):
		frappe.rename_doc("Role Profile", LEGACY_DEPT_SUPERVISOR_PROFILE, DEPT_SUPERVISOR_PROFILE, force=True)

	available_roles = [r for r in DEPT_SUPERVISOR_ROLES if frappe.db.exists("Role", r)]
	if available_roles:
		if frappe.db.exists("Role Profile", DEPT_SUPERVISOR_PROFILE):
			rp = frappe.get_doc("Role Profile", DEPT_SUPERVISOR_PROFILE)
			current_roles = sorted(r.role for r in rp.roles)
			if rp.role_profile != DEPT_SUPERVISOR_PROFILE or current_roles != sorted(available_roles):
				rp.role_profile = DEPT_SUPERVISOR_PROFILE
				rp.set("roles", [{"role": r} for r in available_roles])
				rp.save(ignore_permissions=True)
		else:
			rp = frappe.new_doc("Role Profile")
			rp.role_profile = DEPT_SUPERVISOR_PROFILE
			rp.set("roles", [{"role": r} for r in available_roles])
			rp.save(ignore_permissions=True)

	if frappe.db.exists("Workspace", DEPT_SUPERVISOR_WORKSPACE):
		ws = frappe.get_doc("Workspace", DEPT_SUPERVISOR_WORKSPACE)
	else:
		ws = frappe.new_doc("Workspace")
		ws.name = DEPT_SUPERVISOR_WORKSPACE
		ws.label = DEPT_SUPERVISOR_WORKSPACE

	is_new_ws = ws.is_new()
	ws.title = DEPT_SUPERVISOR_WORKSPACE
	ws.public = 1
	ws.is_hidden = 0
	ws.for_user = ""
	ws.icon = "check"
	ws.module = "Quality Management"
	ws.parent_page = ""
	if frappe.db.exists("Role", "Piece Rate Requester"):
		existing_roles = [r.role for r in (ws.roles or [])]
		if "Piece Rate Requester" not in existing_roles:
			ws.append("roles", {"role": "Piece Rate Requester"})

	desired_by_key = {(s["type"], s["link_to"]): s for s in DEPT_SUPERVISOR_SHORTCUTS}
	desired_by_label = {s["label"]: s for s in DEPT_SUPERVISOR_SHORTCUTS}
	shortcut_rows = []
	seen_labels = set()
	for row in (ws.shortcuts or []) if not is_new_ws else []:
		key = (row.get("type"), row.get("link_to"))
		lbl = row.get("label")
		spec = desired_by_key.get(key) or desired_by_label.get(lbl)
		if spec:
			shortcut_rows.append(
				{
					"label": spec["label"],
					"type": spec["type"],
					"link_to": spec["link_to"],
					"doc_view": spec["doc_view"],
					"color": spec["color"],
				}
			)
			seen_labels.add(spec["label"])
		elif lbl and lbl not in seen_labels:
			extra = {
				k: row.get(k)
				for k in (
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
				if row.get(k) not in (None, "")
			}
			shortcut_rows.append(extra)
			seen_labels.add(lbl)
	for spec in DEPT_SUPERVISOR_SHORTCUTS:
		if spec["label"] not in seen_labels:
			shortcut_rows.append(
				{
					"label": spec["label"],
					"type": spec["type"],
					"link_to": spec["link_to"],
					"doc_view": spec["doc_view"],
					"color": spec["color"],
				}
			)
			seen_labels.add(spec["label"])
	ws.set("shortcuts", shortcut_rows)

	if is_new_ws:
		ws.set("links", [])
		ws.set("charts", [])
		ws.set("number_cards", [])
		ws.set("quick_lists", [])
		ws.set("custom_blocks", [])

	existing_blocks = json.loads(ws.content or "[]") if not is_new_ws else []
	existing_block_labels = {
		b.get("data", {}).get("shortcut_name")
		for b in existing_blocks
		if b.get("type") == "shortcut"
	}
	merged_blocks = list(existing_blocks)
	for s in DEPT_SUPERVISOR_SHORTCUTS:
		if s["label"] not in existing_block_labels:
			merged_blocks.append(
				{"id": s["id"], "type": "shortcut", "data": {"shortcut_name": s["label"], "col": 6}}
			)
	ws.content = json.dumps(merged_blocks, ensure_ascii=False)

	frappe.flags.in_patch = True
	try:
		if is_new_ws:
			ws.insert(ignore_permissions=True)
		else:
			ws.save(ignore_permissions=True)
	finally:
		frappe.flags.in_patch = False

	# User permissions are deliberately NOT touched here. Attaching a Role
	# Profile to a User makes Frappe's User.validate() -> populate_role_profile_roles()
	# delete every role that is not in the profile, so a migrate hook that
	# re-attached "部门主管" silently wiped hand-set permissions (e.g. 某主管's
	# Completion Viewer / Yarn Viewer / Transit Warehouse Manager). Roles,
	# role profiles and the default workspace are now managed by hand in
	# ERPNext and preserved by the nightly DB backup.


def ensure_completion_roles_available() -> None:
	"""Create the completion roles and Role Profiles if missing.

	Definitions only: no User is touched, so the roles stay assignable by hand
	from User > Roles and are never overwritten on migrate.
	"""
	if not frappe.db.exists("DocType", "Completion Order"):
		return

	try:
		from completion.install import ensure_role_profiles, ensure_roles
	except ImportError:
		return

	ensure_roles()
	ensure_role_profiles()


def setup_piece_rate() -> None:
	ensure_roles()
	ensure_workflow()
	ensure_manufacturing_workspace_entries()
	ensure_translations()
	ensure_list_view_settings()
	ensure_department_supervisor_profile_and_home()
	ensure_completion_roles_available()
	frappe.clear_cache()


def after_install() -> None:
	setup_piece_rate()


def after_migrate() -> None:
	setup_piece_rate()
