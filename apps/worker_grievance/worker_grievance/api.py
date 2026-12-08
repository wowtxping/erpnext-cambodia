"""Whitelisted endpoints for the public page and the compliance desk.

Guest endpoints are POST-only: a query code can never be placed in a URL, and
therefore never enters nginx, Cloudflare or browser history. Every guest call
resolves the code to exactly one grievance on the server; no client-supplied
record name is trusted on its own.
"""

from __future__ import annotations

import datetime
import json
import mimetypes

import frappe
from frappe import _

from worker_grievance import attachments
from worker_grievance.constants import DIRECTION_WORKER, STATUS_CLOSED
from worker_grievance.domain import codes, public
from worker_grievance.domain.validation import InvalidInput, clean_category, clean_content
from worker_grievance.security import (
	anonymous_identity,
	check_rate_limit,
	limit_lookup_hour,
	limit_lookup_minute,
	limit_message_hour,
	limit_submit_hour,
	public_page_enabled,
	secret,
)

INVALID_CODE_MESSAGE = "Query code is invalid or the report does not exist."


def _ensure_enabled() -> None:
	if not public_page_enabled():
		frappe.throw(
			_("The anonymous grievance service is temporarily unavailable."),
			frappe.ValidationError,
		)


def _invalid_code() -> None:
	frappe.throw(_(INVALID_CODE_MESSAGE), frappe.ValidationError)


def _list_arg(value: object) -> list:
	if value in (None, ""):
		return []
	if isinstance(value, str):
		try:
			value = json.loads(value)
		except Exception:
			frappe.throw(_("Invalid attachment payload"), frappe.ValidationError)
	if not isinstance(value, list):
		frappe.throw(_("Invalid attachment payload"), frappe.ValidationError)
	return value


def _resolve_grievance(code: object, grievance_id: object = None) -> str:
	if not codes.is_valid_code(code):
		_invalid_code()
	digest = codes.hash_code(code, secret())
	name = frappe.db.get_value("Worker Grievance", {"query_code_hash": digest}, "name")
	if not name:
		_invalid_code()
	if grievance_id and str(grievance_id) != name:
		_invalid_code()
	return name


def _prepare_files(value: object) -> list[tuple[str, bytes]]:
	try:
		return attachments.prepare_evidence(_list_arg(value))
	except attachments.AttachmentError as exc:
		frappe.throw(_(str(exc)), frappe.ValidationError)
		return []


def _store_files(prepared, doctype: str, docname: str) -> list[dict]:
	try:
		return attachments.store_evidence(prepared, doctype, docname)
	except attachments.AttachmentError as exc:
		frappe.throw(_(str(exc)), frappe.ValidationError)
		return []


@frappe.whitelist(allow_guest=True, methods=["POST"])
def submit_grievance(category=None, content=None, attachments=None):
	"""Create an anonymous report and return its one-time query code."""
	_ensure_enabled()
	check_rate_limit("submit:hour", limit_submit_hour(), 3600)

	try:
		clean_content(content)
		clean_category(category)
	except InvalidInput as exc:
		frappe.throw(_(str(exc)), frappe.ValidationError)

	prepared = _prepare_files(attachments)
	query_code = codes.generate_code()
	digest = codes.hash_code(query_code, secret())

	with anonymous_identity():
		doc = frappe.get_doc(
			{
				"doctype": "Worker Grievance",
				"category": category or "",
				"content": content,
				"query_code_hash": digest,
			}
		)
		doc.insert(ignore_permissions=True)
		evidence = _store_files(prepared, "Worker Grievance", doc.name)

	return {
		"grievance_id": doc.name,
		"query_code": codes.format_code(query_code),
		"evidence": evidence,
	}


@frappe.whitelist(allow_guest=True, methods=["POST"])
def track_grievance(code=None, grievance_id=None):
	"""Return the allow-listed public view of one report."""
	_ensure_enabled()
	check_rate_limit("lookup:minute", limit_lookup_minute(), 60)
	check_rate_limit("lookup:hour", limit_lookup_hour(), 3600)

	name = _resolve_grievance(code, grievance_id)
	doc = frappe.get_doc("Worker Grievance", name)

	messages = frappe.get_all(
		"Worker Grievance Message",
		filters={"grievance": name},
		fields=["name", "direction", "content", "sent_on"],
		order_by="sent_on asc",
		limit_page_length=500,
	)
	message_evidence = attachments.evidence_map_for(
		"Worker Grievance Message", [message["name"] for message in messages]
	)
	for message in messages:
		message["evidence"] = message_evidence.get(message["name"], [])

	evidence = attachments.evidence_for("Worker Grievance", name)
	return public.public_grievance(doc.as_dict(), messages, evidence)


@frappe.whitelist(allow_guest=True, methods=["POST"])
def post_worker_message(code=None, grievance_id=None, content=None, attachments=None):
	"""Append a reporter message (optionally with photos) to their own report."""
	_ensure_enabled()
	check_rate_limit("message:hour", limit_message_hour(), 3600)

	name = _resolve_grievance(code, grievance_id)
	doc = frappe.get_doc("Worker Grievance", name)
	if doc.status == STATUS_CLOSED:
		frappe.throw(_("This grievance is closed."), frappe.ValidationError)
	try:
		clean_content(content)
	except InvalidInput as exc:
		frappe.throw(_(str(exc)), frappe.ValidationError)

	prepared = _prepare_files(attachments)
	with anonymous_identity():
		message = frappe.get_doc(
			{
				"doctype": "Worker Grievance Message",
				"grievance": name,
				"direction": DIRECTION_WORKER,
				"content": content,
			}
		)
		message.insert(ignore_permissions=True)
		evidence = _store_files(prepared, "Worker Grievance Message", message.name)

	return {
		"ok": True,
		"message": public.public_message(
			{
				"name": message.name,
				"direction": message.direction,
				"content": message.content,
				"sent_on": message.sent_on,
				"evidence": evidence,
			}
		),
	}


@frappe.whitelist(allow_guest=True, methods=["POST"])
def download_attachment(code=None, grievance_id=None, file_id=None):
	"""Stream one private evidence file after validating code and ownership."""
	_ensure_enabled()
	check_rate_limit("download:hour", limit_lookup_hour(), 3600)

	name = _resolve_grievance(code, grievance_id)
	file_doc = attachments.authorize_file(file_id, name)
	content = file_doc.get_content()

	frappe.local.response.filename = file_doc.file_name
	frappe.local.response.filecontent = content
	frappe.local.response.content_type = (
		mimetypes.guess_type(file_doc.file_name)[0] or "application/octet-stream"
	)
	frappe.local.response.display_content_as = "attachment"
	frappe.local.response.type = "download"


@frappe.whitelist(methods=["POST"])
def add_compliance_reply(grievance=None, content=None, attachments=None):
	"""Desk-side reply. Never exposed to guests; keeps the officer's audit id."""
	if not grievance:
		frappe.throw(_("A grievance is required"), frappe.ValidationError)

	doc = frappe.get_doc("Worker Grievance", grievance)
	frappe.has_permission("Worker Grievance", "write", doc=doc, throw=True)
	if doc.status == STATUS_CLOSED:
		frappe.throw(_("This grievance is closed. Reopen it before replying."), frappe.ValidationError)

	try:
		clean_content(content)
	except InvalidInput as exc:
		frappe.throw(_(str(exc)), frappe.ValidationError)

	prepared = _prepare_files(attachments)
	message = frappe.get_doc(
		{
			"doctype": "Worker Grievance Message",
			"grievance": doc.name,
			"content": content,
		}
	)
	message.insert()
	evidence = _store_files(prepared, "Worker Grievance Message", message.name)
	return {
		"name": message.name,
		"message": public.public_message(
			{
				"name": message.name,
				"direction": message.direction,
				"content": message.content,
				"sent_on": message.sent_on,
				"evidence": evidence,
			}
		),
	}


@frappe.whitelist(methods=["POST"])
def grievance_stats(from_date=None, to_date=None):
	"""Aggregates for the compliance dashboard. Counts only, never content."""
	frappe.has_permission("Worker Grievance", "read", throw=True)

	where = ["1=1"]
	params: list = []
	if from_date:
		where.append("g.received_on >= %s")
		params.append(datetime.datetime.combine(frappe.utils.getdate(from_date), datetime.time.min))
	if to_date:
		where.append("g.received_on < %s")
		params.append(
			datetime.datetime.combine(
				frappe.utils.add_days(frappe.utils.getdate(to_date), 1), datetime.time.min
			)
		)
	clause = " and ".join(where)

	summary = frappe.db.sql(
		f"""
		select
			count(*) as total,
			sum(g.status = '待处理') as pending,
			sum(g.status = '调查中') as investigating,
			sum(g.status = '已解决') as resolved,
			sum(g.status = '已关闭') as closed,
			avg(case when g.first_response_on is not null
				then timestampdiff(minute, g.received_on, g.first_response_on) end) / 1440 as avg_first_response_days,
			avg(case when g.closed_on is not null
				then datediff(g.closed_on, date(g.received_on)) end) as avg_close_days,
			sum(g.status = '待处理' and g.received_on < now() - interval 2 day) as overdue_pending,
			sum(g.status = '调查中' and g.received_on < now() - interval 14 day) as overdue_investigating
		from `tabWorker Grievance` g
		where {clause}
		""",
		params,
		as_dict=True,
	)[0]

	by_category = frappe.db.sql(
		f"""
		select coalesce(nullif(g.category, ''), '未分类') as category, count(*) as count
		from `tabWorker Grievance` g
		where {clause}
		group by category
		order by count desc
		""",
		params,
		as_dict=True,
	)

	monthly = frappe.db.sql(
		f"""
		select date_format(g.received_on, '%%Y-%%m') as month,
			count(*) as total,
			sum(g.status = '已关闭') as closed
		from `tabWorker Grievance` g
		where {clause}
		group by month
		order by month desc
		limit 6
		""",
		params,
		as_dict=True,
	)

	total = int(summary.total or 0)
	closed = int(summary.closed or 0)
	return {
		"total": total,
		"by_status": {
			"待处理": int(summary.pending or 0),
			"调查中": int(summary.investigating or 0),
			"已解决": int(summary.resolved or 0),
			"已关闭": closed,
		},
		"by_category": [
			{"category": row.category, "count": int(row.count or 0)} for row in by_category
		],
		"closure_rate": round(closed / total * 100, 1) if total else 0,
		"avg_first_response_days": round(float(summary.avg_first_response_days), 1)
		if summary.avg_first_response_days is not None
		else None,
		"avg_close_days": round(float(summary.avg_close_days), 1)
		if summary.avg_close_days is not None
		else None,
		"overdue": {
			"pending": int(summary.overdue_pending or 0),
			"investigating": int(summary.overdue_investigating or 0),
		},
		"monthly": [
			{
				"month": row.month,
				"total": int(row.total or 0),
				"closed": int(row.closed or 0),
			}
			for row in reversed(monthly)
		],
		"generated_at": frappe.utils.now_datetime().isoformat(sep=" ", timespec="seconds"),
	}
