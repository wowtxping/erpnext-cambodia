"""Private, metadata-free evidence attachments."""

from __future__ import annotations

import base64
import binascii
import mimetypes
import secrets

import frappe

from worker_grievance.domain.images import ImageValidationError, strip_and_reencode
from worker_grievance.domain.public import public_file
from worker_grievance.security import max_attachment_bytes, max_attachments

EVIDENCE_DOCTYPES = ("Worker Grievance", "Worker Grievance Message")


class AttachmentError(ValueError):
	pass


def _decode(item: object) -> bytes:
	if not isinstance(item, dict):
		raise AttachmentError("invalid attachment")
	data = item.get("data")
	if not isinstance(data, str) or not data:
		raise AttachmentError("empty attachment")
	if data.startswith("data:"):
		data = data.split(",", 1)[-1]
	try:
		raw = base64.b64decode(data, validate=True)
	except (binascii.Error, ValueError) as exc:
		raise AttachmentError("invalid attachment encoding") from exc
	if not raw:
		raise AttachmentError("empty attachment")
	if len(raw) > max_attachment_bytes():
		raise AttachmentError("attachment is too large")
	return raw


def _clean(raw: bytes) -> tuple[bytes, str]:
	try:
		content, extension = strip_and_reencode(raw)
	except ImageValidationError as exc:
		raise AttachmentError(str(exc)) from exc
	if len(content) > max_attachment_bytes():
		raise AttachmentError("processed attachment is too large")
	return content, extension


def prepare_evidence(attachments: object) -> list[tuple[str, bytes]]:
	"""Validate and re-encode every image before the parent record is created.

	Returns ``(filename, content)`` pairs. Nothing is written to disk yet, so an
	invalid image cannot leave a half-created report behind.
	"""
	items = attachments or []
	if isinstance(items, str):
		raise AttachmentError("attachments must be a list")
	if not isinstance(items, list):
		raise AttachmentError("attachments must be a list")
	if len(items) > max_attachments():
		raise AttachmentError("too many attachments")

	prepared = []
	for item in items:
		content, extension = _clean(_decode(item))
		filename = f"evidence-{secrets.token_hex(10)}{extension}"
		prepared.append((filename, content))
	return prepared


def store_evidence(prepared: list[tuple[str, bytes]], doctype: str, docname: str) -> list[dict]:
	"""Store already-prepared images as private File records."""
	if doctype not in EVIDENCE_DOCTYPES:
		raise AttachmentError("invalid attachment target")
	if not prepared:
		return []

	from frappe.utils.file_manager import save_file

	saved = []
	for filename, content in prepared:
		try:
			file_doc = save_file(filename, content, doctype, docname, is_private=1)
		except Exception as exc:
			raise AttachmentError("could not store attachment") from exc
		saved.append(
			public_file(
				{
					"name": file_doc.name,
					"file_name": file_doc.file_name,
					"file_size": file_doc.file_size,
					"content_type": mimetypes.guess_type(file_doc.file_name)[0]
					or "application/octet-stream",
				},
				doctype,
			)
		)

	if saved:
		field = "evidence_count"
		current = frappe.db.get_value(doctype, docname, field) or 0
		frappe.db.set_value(doctype, docname, field, int(current) + len(saved), update_modified=False)
	return saved


def save_evidence(attachments: object, doctype: str, docname: str) -> list[dict]:
	"""Convenience wrapper used by callers that do not need two-phase handling."""
	return store_evidence(prepare_evidence(attachments), doctype, docname)


def evidence_map_for(doctype: str, docnames: list[str] | tuple[str, ...]) -> dict[str, list[dict]]:
	if doctype not in EVIDENCE_DOCTYPES:
		return {}
	names = [name for name in dict.fromkeys(docnames or ()) if name]
	if not names:
		return {}
	rows = frappe.db.sql(
		"""
		select name, file_name, file_size, file_type, attached_to_name
		from `tabFile`
		where attached_to_doctype = %s
			and attached_to_name in %s
			and is_private = 1
		order by creation asc
		""",
		(doctype, tuple(names)),
		as_dict=True,
	)
	grouped: dict[str, list[dict]] = {name: [] for name in names}
	for row in rows:
		parent = row.get("attached_to_name")
		if parent not in grouped:
			continue
		grouped[parent].append(
			public_file(
				{
					"name": row.get("name"),
					"file_name": row.get("file_name"),
					"file_size": row.get("file_size"),
					"content_type": mimetypes.guess_type(row.get("file_name") or "")[0]
					or "application/octet-stream",
				},
				doctype,
			)
		)
	return grouped


def evidence_for(doctype: str, docname: str) -> list[dict]:
	if doctype not in EVIDENCE_DOCTYPES:
		return []
	rows = frappe.get_all(
		"File",
		filters={
			"attached_to_doctype": doctype,
			"attached_to_name": docname,
			"is_private": 1,
		},
		fields=["name", "file_name", "file_size", "file_type"],
		order_by="creation asc",
		limit_page_length=50,
	)
	return [
		public_file(
			{
				"name": row.name,
				"file_name": row.file_name,
				"file_size": row.file_size,
				"content_type": mimetypes.guess_type(row.file_name)[0]
				or "application/octet-stream",
			},
			doctype,
		)
		for row in rows
	]


def authorize_file(file_id: object, grievance: str):
	"""Return a private File only when it belongs to this grievance.

	Both the parent record and every message are checked against the grievance
	name resolved from the query code, so a valid code cannot be paired with a
	file id from another report.
	"""
	if not isinstance(file_id, str) or not file_id:
		raise frappe.PermissionError("Not permitted")
	try:
		file_doc = frappe.get_doc("File", file_id)
	except frappe.DoesNotExistError:
		raise frappe.PermissionError("Not permitted") from None
	except Exception:
		raise frappe.PermissionError("Not permitted") from None

	if not file_doc.is_private:
		raise frappe.PermissionError("Not permitted")

	if (
		file_doc.attached_to_doctype == "Worker Grievance"
		and file_doc.attached_to_name == grievance
	):
		return file_doc

	if file_doc.attached_to_doctype == "Worker Grievance Message" and file_doc.attached_to_name:
		owner_grievance = frappe.db.get_value(
			"Worker Grievance Message", file_doc.attached_to_name, "grievance"
		)
		if owner_grievance == grievance:
			return file_doc

	raise frappe.PermissionError("Not permitted")
