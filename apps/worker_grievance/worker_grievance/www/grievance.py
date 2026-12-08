"""Public worker page controller.

The page is a standalone document (it contains </body>), so Frappe does not wrap
it in the website base template and no ERPNext navigation, login widget or
analytics is rendered.
"""

from __future__ import annotations

import json

import frappe

from worker_grievance.constants import (
	CATEGORIES,
	CATEGORY_LABELS,
	DIRECTION_LABELS,
	STATUSES,
	STATUS_LABELS,
)
from worker_grievance.security import max_attachment_bytes, max_attachments, public_page_enabled

no_cache = 1
sitemap = 0


def _csrf_token() -> str:
	try:
		if frappe.session.user == "Guest":
			return ""
		# Frappe generates the session CSRF token lazily. Reading it directly is
		# often empty on a fresh login, so ask the session helper to create it.
		from frappe.sessions import get_csrf_token

		return get_csrf_token() or ""
	except Exception:
		return ""


def get_context(context):
	context.no_cache = 1
	context.sitemap = 0
	context.csrf_token = _csrf_token()
	context.config_json = json.dumps(
		{
			"enabled": bool(public_page_enabled()),
			"categories": [
				{"value": category, **CATEGORY_LABELS[category]} for category in CATEGORIES
			],
			"statuses": [{"value": status, **STATUS_LABELS[status]} for status in STATUSES],
			"directions": DIRECTION_LABELS,
			"maxAttachmentMb": max(1, max_attachment_bytes() // (1024 * 1024)),
			"maxAttachments": max(1, max_attachments()),
		},
		ensure_ascii=False,
	)
	context.max_attachment_mb = max(1, max_attachment_bytes() // (1024 * 1024))
	context.max_attachments = max(1, max_attachments())
	return context
