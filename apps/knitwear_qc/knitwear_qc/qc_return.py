"""质检单退回：主管签名前，主管可以把已提交的质检单退回给 QC 修改。

退回后质检单回到草稿（docstatus 0，单号不变），清掉 QC 签名，
QC 改完重新点「提交」时会再次触屏签名。主管签过名后不能退回。
"""

import frappe

DOCTYPE = "Quality Inspection"
SUPERVISOR_ROLES = ("Quality Manager", "System Manager")
TASK_DONE = "已完成 Done"
TASK_IN_PROGRESS = "进行中 In Progress"
COMMENT_PREFIX = "主管退回 / Returned by supervisor"

# 退回时清空，让 QC 重新提交时必须重新签名
QC_SIGNATURE_FIELDS = ("qc_signature", "qc_signed_by", "qc_signed_on")

NOT_SUPERVISOR_MSG = "只有主管可以退回 / Only supervisors can return"
NOT_FOUND_MSG = "质检单不存在 / Inspection not found"
NOT_SUBMITTED_MSG = "只能退回已提交的质检单 / Only submitted inspections can be returned"
ALREADY_SIGNED_MSG = "主管已签名，不能退回 / Already signed by supervisor, cannot return"


def is_supervisor(roles):
	return any(r in SUPERVISOR_ROLES for r in (roles or ()))


def check_can_return(doc, roles):
	"""返回 None 表示可以退回，否则返回错误信息。"""
	if not is_supervisor(roles):
		return NOT_SUPERVISOR_MSG
	if doc is None:
		return NOT_FOUND_MSG
	if doc.get("docstatus") != 1:
		return NOT_SUBMITTED_MSG
	if (doc.get("supervisor_signature") or "").strip():
		return ALREADY_SIGNED_MSG
	return None


def comment_text(full_name, reason=None):
	text = COMMENT_PREFIX + ": " + (full_name or "")
	reason = (reason or "").strip()
	if reason:
		text += "\n退回原因 / Reason: " + reason
	return text


def _child_doctypes(meta):
	return sorted({df.options for df in meta.get_table_fields() if df.options})


@frappe.whitelist(methods=["POST"])
def return_to_draft(name, reason=None):
	"""主管退回质检单：已提交 → 草稿。"""
	name = (name or "").strip()
	user = frappe.session.user
	doc = frappe.get_doc(DOCTYPE, name) if name and frappe.db.exists(DOCTYPE, name) else None
	error = check_can_return(doc, frappe.get_roles(user))
	if error:
		frappe.throw(error, title="不能退回 / Cannot Return")

	# 锁行再查一次，防止主管同时签名
	current = frappe.db.get_value(
		DOCTYPE, name, ["docstatus", "supervisor_signature"], as_dict=True, for_update=True
	)
	error = check_can_return(current, frappe.get_roles(user))
	if error:
		frappe.throw(error, title="不能退回 / Cannot Return")

	# 父表 + 所有子表一起改回草稿，单号不变
	updates = {"docstatus": 0}
	meta = frappe.get_meta(DOCTYPE)
	for field in QC_SIGNATURE_FIELDS:
		if meta.has_field(field):
			updates[field] = None
	frappe.db.set_value(DOCTYPE, name, updates, update_modified=True)
	for child in _child_doctypes(meta):
		frappe.db.sql(
			"update `tab{0}` set docstatus = 0 where parent = %s and parenttype = %s".format(child),
			(name, DOCTYPE),
		)

	# ERPNext 提交时会把质检单号写回来源单据；退回时按草稿状态清掉
	if (doc.get("reference_type") or "").strip() and (doc.get("reference_name") or "").strip():
		doc.docstatus = 0
		doc.update_qc_reference()

	# 提交时任务被标记为已完成；退回后改回进行中
	if frappe.db.exists("DocType", "QC Inspection Task"):
		for task in frappe.get_all(
			"QC Inspection Task",
			filters={"quality_inspection": name, "status": TASK_DONE},
			pluck="name",
		):
			frappe.db.set_value("QC Inspection Task", task, "status", TASK_IN_PROGRESS)

	frappe.clear_document_cache(DOCTYPE, name)
	full_name = frappe.db.get_value("User", user, "full_name") or user
	frappe.get_doc(DOCTYPE, name).add_comment("Comment", comment_text(full_name, reason))

	from knitwear_qc.realtime import notify_update

	notify_update()
	return {"ok": True, "name": name}
