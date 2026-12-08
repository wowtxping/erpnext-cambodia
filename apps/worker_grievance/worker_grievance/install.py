"""Idempotent install / migrate setup for the worker grievance app."""

from __future__ import annotations

import json

import frappe

from worker_grievance.constants import (
	APP_NAME,
	COMPLIANCE_ROLE,
	COMPLIANCE_ROLE_PROFILE,
	MODULE_NAME,
	STATUS_CLOSED,
	STATUS_INVESTIGATING,
	STATUS_PENDING,
	STATUS_RESOLVED,
	SYSTEM_USER,
	SYSTEM_USER_FIRST_NAME,
)

WORKFLOW_NAME = "Worker Grievance Flow"
WORKSPACE_NAME = "匿名举报"
NOTIFICATION_SUBJECT_GRIEVANCE = "新的匿名举报"
NOTIFICATION_SUBJECT_MESSAGE = "举报人补充消息"

ZH_TRANSLATIONS = {
	"Worker Grievance": "匿名举报",
	"Worker Grievance Message": "举报消息",
	"Worker Grievance Settings": "匿名举报设置",
	"Worker Grievance Register": "匿名举报台账",
	"Compliance Officer": "合规专员",
	"Worker Grievance Flow": "匿名举报处理流程",
}


def ensure_roles() -> None:
	if not frappe.db.exists("Role", COMPLIANCE_ROLE):
		frappe.get_doc(
			{
				"doctype": "Role",
				"role_name": COMPLIANCE_ROLE,
				"desk_access": 1,
			}
		).insert(ignore_permissions=True)


def ensure_role_profile() -> None:
	if not frappe.db.exists("DocType", "Role Profile"):
		return
	if frappe.db.exists("Role Profile", COMPLIANCE_ROLE_PROFILE):
		profile = frappe.get_doc("Role Profile", COMPLIANCE_ROLE_PROFILE)
		roles = [row.role for row in (profile.roles or [])]
		if roles != [COMPLIANCE_ROLE]:
			profile.set("roles", [{"role": COMPLIANCE_ROLE}])
			profile.save(ignore_permissions=True)
	else:
		profile = frappe.new_doc("Role Profile")
		profile.role_profile = COMPLIANCE_ROLE_PROFILE
		profile.set("roles", [{"role": COMPLIANCE_ROLE}])
		profile.insert(ignore_permissions=True)


def ensure_system_user() -> None:
	"""Create the role-less owner used for every anonymous record."""
	if frappe.db.exists("User", SYSTEM_USER):
		frappe.db.set_value("User", SYSTEM_USER, "enabled", 1, update_modified=False)
		return

	user = frappe.get_doc(
		{
			"doctype": "User",
			"email": SYSTEM_USER,
			"first_name": SYSTEM_USER_FIRST_NAME,
			"user_type": "System User",
			"enabled": 1,
			"send_welcome_email": 0,
		}
	)
	user.insert(ignore_permissions=True)
	# A role-less system user cannot read desk data, but Frappe sometimes adds
	# implicit roles during user creation; make the intent explicit.
	frappe.db.delete("Has Role", {"parent": SYSTEM_USER, "parenttype": "User"})


def ensure_settings() -> None:
	if not frappe.db.exists("DocType", "Worker Grievance Settings"):
		return
	if not frappe.db.exists("Worker Grievance Settings", "Worker Grievance Settings"):
		doc = frappe.new_doc("Worker Grievance Settings")
		doc.insert(ignore_permissions=True)


def _workflow_states() -> list[dict]:
	states = []
	for state in (STATUS_PENDING, STATUS_INVESTIGATING, STATUS_RESOLVED, STATUS_CLOSED):
		for role in (COMPLIANCE_ROLE, "System Manager"):
			states.append({"state": state, "doc_status": 0, "allow_edit": role})
	return states


def _workflow_transitions() -> list[dict]:
	return [
		{
			"state": STATUS_PENDING,
			"action": "开始调查",
			"next_state": STATUS_INVESTIGATING,
			"allowed": COMPLIANCE_ROLE,
			"allow_self_approval": 1,
		},
		{
			"state": STATUS_INVESTIGATING,
			"action": "标记已解决",
			"next_state": STATUS_RESOLVED,
			"allowed": COMPLIANCE_ROLE,
			"allow_self_approval": 1,
		},
		{
			"state": STATUS_RESOLVED,
			"action": "关闭举报",
			"next_state": STATUS_CLOSED,
			"allowed": COMPLIANCE_ROLE,
			"allow_self_approval": 1,
		},
		{
			"state": STATUS_RESOLVED,
			"action": "重新调查",
			"next_state": STATUS_INVESTIGATING,
			"allowed": COMPLIANCE_ROLE,
			"allow_self_approval": 1,
		},
		{
			"state": STATUS_CLOSED,
			"action": "重新打开",
			"next_state": STATUS_INVESTIGATING,
			"allowed": "System Manager",
			"allow_self_approval": 1,
		},
	]


WORKFLOW_ACTIONS = ("开始调查", "标记已解决", "关闭举报", "重新调查", "重新打开")


def ensure_workflow_action_masters() -> None:
	"""Workflow Transition.action links to Workflow Action Master."""
	if not frappe.db.exists("DocType", "Workflow Action Master"):
		return
	for action in WORKFLOW_ACTIONS:
		if frappe.db.exists("Workflow Action Master", action):
			continue
		frappe.get_doc(
			{
				"doctype": "Workflow Action Master",
				"workflow_action_name": action,
			}
		).insert(ignore_permissions=True)


def ensure_workflow_states() -> None:
	"""Workflow Document State.state is a link; create the states first."""
	if not frappe.db.exists("DocType", "Workflow State"):
		return
	styles = {
		STATUS_PENDING: "Warning",
		STATUS_INVESTIGATING: "Info",
		STATUS_RESOLVED: "Success",
		STATUS_CLOSED: "Inverse",
	}
	for state, style in styles.items():
		if frappe.db.exists("Workflow State", state):
			continue
		frappe.get_doc(
			{
				"doctype": "Workflow State",
				"workflow_state_name": state,
				"style": style,
			}
		).insert(ignore_permissions=True)


def ensure_workflow() -> None:
	if not frappe.db.exists("DocType", "Workflow"):
		return

	values = {
		"workflow_name": WORKFLOW_NAME,
		"document_type": "Worker Grievance",
		"workflow_state_field": "status",
		"is_active": 1,
		"override_status": 0,
		"send_email_alert": 0,
		"enable_action_confirmation": 0,
	}
	if frappe.db.exists("Workflow", WORKFLOW_NAME):
		workflow = frappe.get_doc("Workflow", WORKFLOW_NAME)
	else:
		workflow = frappe.new_doc("Workflow")
		workflow.workflow_name = WORKFLOW_NAME

	for fieldname, value in values.items():
		workflow.set(fieldname, value)
	workflow.set("states", _workflow_states())
	workflow.set("transitions", _workflow_transitions())
	workflow.save(ignore_permissions=True)


def _upsert_notification(subject: str, values: dict) -> None:
	if not frappe.db.exists("DocType", "Notification"):
		return
	if frappe.db.exists("Notification", subject):
		doc = frappe.get_doc("Notification", subject)
	else:
		doc = frappe.new_doc("Notification")
		doc.subject = subject
	for fieldname, value in values.items():
		doc.set(fieldname, value)
	doc.save(ignore_permissions=True)


def ensure_notifications() -> None:
	"""Notify everyone holding the compliance role.

	Messages deliberately contain the report id and nothing else: no category,
	no content, no attachment names. System notifications are created by a
	background job after commit, so no Notification Log row is owned by the
	worker's session.
	"""
	if not frappe.db.exists("DocType", "Notification"):
		return

	common = {
		"enabled": 1,
		"channel": "Email",
		"event": "New",
		"send_system_notification": 1,
		"notification_type": "Alert" if frappe.db.exists("Notification Type", "Alert") else None,
		"message_type": "Markdown",
		"is_standard": 0,
		"module": None,
	}

	_upsert_notification(
		NOTIFICATION_SUBJECT_GRIEVANCE,
		{
			**common,
			"document_type": "Worker Grievance",
			"subject": NOTIFICATION_SUBJECT_GRIEVANCE,
			"message": "收到新的匿名举报 **{{ doc.name }}**。请登录 ERPNext 查看并开始处理。",
			"condition": None,
			"condition_type": "Python",
			"recipients": [{"receiver_by_role": COMPLIANCE_ROLE}],
		},
	)

	_upsert_notification(
		NOTIFICATION_SUBJECT_MESSAGE,
		{
			**common,
			"document_type": "Worker Grievance Message",
			"subject": NOTIFICATION_SUBJECT_MESSAGE,
			"message": "匿名举报 **{{ doc.grievance }}** 收到举报人的新消息。请登录 ERPNext 查看。",
			"condition": 'doc.direction == "举报人"',
			"condition_type": "Python",
			"recipients": [{"receiver_by_role": COMPLIANCE_ROLE}],
		},
	)


def ensure_translations() -> None:
	if not frappe.db.exists("DocType", "Translation"):
		return
	for source_text, translated_text in ZH_TRANSLATIONS.items():
		existing = frappe.db.get_value(
			"Translation", {"language": "zh", "source_text": source_text}, "name"
		)
		if existing:
			continue
		frappe.get_doc(
			{
				"doctype": "Translation",
				"language": "zh",
				"source_text": source_text,
				"translated_text": translated_text,
			}
		).insert(ignore_permissions=True)


def ensure_workspace() -> None:
	if not frappe.db.exists("DocType", "Workspace"):
		return

	shortcuts = [
		{
			"type": "DocType",
			"link_to": "Worker Grievance",
			"label": "举报记录",
			"doc_view": "List",
			"color": "Blue",
		},
		{"type": "Page", "link_to": "worker-grievance-dashboard", "label": "处理看板", "color": "Orange"},
		{
			"type": "Report",
			"link_to": "Worker Grievance Register",
			"label": "脱敏台账",
			"report_ref_doctype": "Worker Grievance",
			"color": "Green",
		},
		{
			"type": "DocType",
			"link_to": "Worker Grievance Settings",
			"label": "匿名举报设置",
			"doc_view": "List",
			"color": "Grey",
		},
	]
	content = [
		{"id": f"worker-grievance-ws-{index}", "type": "shortcut", "data": {"shortcut_name": shortcut["label"], "col": 4}}
		for index, shortcut in enumerate(shortcuts)
	]

	if frappe.db.exists("Workspace", WORKSPACE_NAME):
		workspace = frappe.get_doc("Workspace", WORKSPACE_NAME)
	else:
		workspace = frappe.new_doc("Workspace")
	workspace.label = WORKSPACE_NAME
	workspace.title = WORKSPACE_NAME
	workspace.module = MODULE_NAME
	workspace.icon = "shield"
	workspace.public = 1
	workspace.is_hidden = 0
	workspace.set("shortcuts", shortcuts)
	workspace.content = json.dumps(content, ensure_ascii=False)

	frappe.flags.in_patch = True
	try:
		if workspace.is_new():
			workspace.insert(ignore_permissions=True)
		else:
			workspace.save(ignore_permissions=True)
	finally:
		frappe.flags.in_patch = False


def ensure_desktop_icon() -> None:
	if not frappe.db.exists("DocType", "Desktop Icon"):
		return

	desired = {
		"label": WORKSPACE_NAME,
		"icon_type": "Link",
		"link_type": "Workspace Sidebar",
		"link_to": MODULE_NAME,
		"link": "",
		"app": APP_NAME,
		"icon": "shield",
		"bg_color": "blue",
		"hidden": 0,
		"standard": 0,
	}
	existing_name = frappe.db.exists("Desktop Icon", WORKSPACE_NAME) or frappe.db.exists(
		"Desktop Icon", {"label": WORKSPACE_NAME}
	)
	if existing_name:
		icon = frappe.get_doc("Desktop Icon", existing_name)
		changed = False
		for fieldname, value in desired.items():
			current = icon.get(fieldname)
			if isinstance(value, int):
				differs = int(current or 0) != value
			else:
				differs = (current or "") != value
			if differs:
				icon.set(fieldname, value)
				changed = True
		if changed:
			icon.flags.ignore_links = True
			icon.save(ignore_permissions=True)
	else:
		icon = frappe.new_doc("Desktop Icon")
		icon.update(desired)
		icon.insert(ignore_permissions=True, ignore_links=True)


def setup_worker_grievance() -> None:
	ensure_roles()
	ensure_role_profile()
	ensure_system_user()
	ensure_settings()
	ensure_workflow_states()
	ensure_workflow_action_masters()
	ensure_workflow()
	ensure_notifications()
	ensure_translations()
	ensure_workspace()
	ensure_desktop_icon()
	frappe.clear_cache()


def after_install() -> None:
	setup_worker_grievance()


def after_migrate() -> None:
	setup_worker_grievance()
