"""Public (worker-facing) projections.

These functions are deliberately allow-lists. Adding a field to the DocType
never exposes it to the public API; it must be added here explicitly.
"""

from __future__ import annotations


def _text(value) -> str:
	return "" if value is None else str(value)


def public_message(row: dict) -> dict:
	return {
		"id": _text(row.get("name")),
		"direction": _text(row.get("direction")),
		"content": _text(row.get("content")),
		"sent_on": _text(row.get("sent_on")),
		"evidence": list(row.get("evidence") or []),
	}


def public_grievance(doc: dict, messages: list[dict], evidence: list[dict]) -> dict:
	"""Return only the fields a reporter is allowed to see.

	``handler``, ``first_response_on``, ``internal_findings``,
	``corrective_action``, ``query_code_hash``, ``owner`` and every other
	internal column are intentionally absent.
	"""
	return {
		"id": _text(doc.get("name")),
		"category": _text(doc.get("category")),
		"content": _text(doc.get("content")),
		"status": _text(doc.get("status")),
		"received_on": _text(doc.get("received_on")),
		"closed_on": _text(doc.get("closed_on")) or None,
		"evidence": list(evidence or []),
		"messages": [public_message(message) for message in messages],
	}


def public_file(file_doc: dict, attached_to: str) -> dict:
	"""Return non-identifying metadata for a private evidence file."""
	name = _text(file_doc.get("file_name"))
	return {
		"id": _text(file_doc.get("name")),
		"name": name,
		"size": int(file_doc.get("file_size") or 0),
		"content_type": _text(file_doc.get("content_type")),
		"attached_to": attached_to,
	}
