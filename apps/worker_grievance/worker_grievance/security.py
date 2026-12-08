"""Security helpers: anonymous identity, rate limiting and page headers."""

from __future__ import annotations

import hashlib
import hmac
import time
from contextlib import contextmanager

import frappe

from worker_grievance.constants import (
	DEFAULT_LOOKUP_PER_HOUR,
	DEFAULT_LOOKUP_PER_MINUTE,
	DEFAULT_MAX_ATTACHMENT_MB,
	DEFAULT_MAX_ATTACHMENTS,
	DEFAULT_MESSAGE_PER_HOUR,
	DEFAULT_SUBMIT_PER_HOUR,
	SYSTEM_USER,
)

PUBLIC_PATH = "/grievance"
PUBLIC_API_PREFIX = "/api/method/worker_grievance.api."


def secret() -> str:
	"""Return the server-side pepper used to hash query codes.

	``encryption_key`` is generated per site and kept in site_config.json, so it
	is present after a database restore and never lands in a database dump.
	"""
	value = (frappe.local.conf or {}).get("encryption_key")
	if not value:
		frappe.throw("Site encryption_key is missing; anonymous intake is disabled.")
	return str(value)


@contextmanager
def anonymous_identity():
	"""Run a block as the role-less intake user without touching the session.

	``frappe.set_user`` would reset the session id and form dict, which breaks
	the surrounding request (and could log a signed-in worker out). Only the
	in-memory identity is swapped here, so ``owner``/``modified_by`` and every
	side effect (File owner, Email Queue owner, Notification Log owner) point at
	the intake user while the worker's session stays intact.
	"""
	session = frappe.local.session
	previous_user = session.user
	previous_roles = getattr(frappe.local, "role_permissions", None)
	previous_perms = getattr(frappe.local, "user_perms", None)

	session.user = SYSTEM_USER
	frappe.local.role_permissions = {}
	frappe.local.user_perms = None
	try:
		yield
	finally:
		session.user = previous_user
		frappe.local.role_permissions = previous_roles or {}
		frappe.local.user_perms = previous_perms


def rate_limit_key(scope: str, window_seconds: int, now: int | None = None) -> str:
	"""Build a non-reversible, rotating Redis key for the caller's IP.

	Only a truncated HMAC of the IP is stored, and the key expires with the
	window, so the app never keeps a readable IP address.
	"""
	ip = getattr(frappe.local, "request_ip", None) or "0.0.0.0"
	timestamp = int(time.time() if now is None else now)
	bucket = timestamp // window_seconds
	digest = hmac.new(secret().encode("utf-8"), f"{scope}:{ip}".encode("utf-8"), hashlib.sha256).hexdigest()[:32]
	return f"wg:rate:{scope}:{digest}:{bucket}"


def check_rate_limit(scope: str, limit: int, window_seconds: int) -> None:
	if not limit or limit <= 0:
		return
	key = frappe.cache.make_key(rate_limit_key(scope, window_seconds))
	try:
		count = frappe.cache.incrby(key, 1)
		if count == 1:
			frappe.cache.expire(key, window_seconds + 30)
	except Exception:
		# Redis is part of the Frappe runtime; if it is unavailable, do not take
		# the worker-facing form down. The 60-bit code remains unguessable.
		return
	if count and int(count) > int(limit):
		raise frappe.TooManyRequestsError(
			"Too many requests. Please wait a few minutes and try again."
		)


def settings():
	"""Return Worker Grievance Settings, tolerating the pre-migrate state."""
	if not frappe.db or not frappe.db.exists("DocType", "Worker Grievance Settings"):
		return None
	return frappe.get_cached_doc("Worker Grievance Settings")


def setting(fieldname: str, default):
	doc = settings()
	value = doc.get(fieldname) if doc else None
	return default if value in (None, "") else value


def public_page_enabled() -> bool:
	doc = settings()
	return bool(doc.enabled) if doc else True


def max_attachment_bytes() -> int:
	return int(setting("max_attachment_mb", DEFAULT_MAX_ATTACHMENT_MB)) * 1024 * 1024


def max_attachments() -> int:
	return int(setting("max_attachments", DEFAULT_MAX_ATTACHMENTS))


def limit_lookup_minute() -> int:
	return int(setting("lookup_limit_per_minute", DEFAULT_LOOKUP_PER_MINUTE))


def limit_lookup_hour() -> int:
	return int(setting("lookup_limit_per_hour", DEFAULT_LOOKUP_PER_HOUR))


def limit_submit_hour() -> int:
	return int(setting("submit_limit_per_hour", DEFAULT_SUBMIT_PER_HOUR))


def limit_message_hour() -> int:
	return int(setting("message_limit_per_hour", DEFAULT_MESSAGE_PER_HOUR))


def block_guest_settings_api() -> None:
	"""Return 403 instead of a 500 for the settings Single's generic API.

	Frappe's /api/resource handler queries a table that does not exist for a
	Single before it evaluates role permissions. Guests have no legitimate
	reason to reach this DocType, so reject it at the door.
	"""
	request = getattr(frappe.local, "request", None)
	if request is None or frappe.session.user != "Guest":
		return
	if (request.path or "").startswith("/api/resource/Worker Grievance Settings"):
		raise frappe.PermissionError("Not permitted")


def apply_public_page_headers(response=None, request=None) -> None:
	"""Add hardening headers to the worker page and its API responses."""
	if response is None or request is None:
		return
	path = request.path or ""
	if not (path == PUBLIC_PATH or path.startswith(PUBLIC_PATH + "/") or path.startswith(PUBLIC_API_PREFIX)):
		return

	headers = response.headers
	headers["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
	headers["Pragma"] = "no-cache"
	headers["X-Content-Type-Options"] = "nosniff"
	headers["X-Robots-Tag"] = "noindex, nofollow, noarchive, nosnippet"
	headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=(self)"
	headers["Content-Security-Policy"] = (
		"default-src 'none'; "
		"script-src 'self'; "
		"style-src 'self' 'unsafe-inline'; "
		"img-src 'self' data: blob:; "
		"connect-src 'self'; "
		"font-src 'self'; "
		"form-action 'self'; "
		"frame-ancestors 'none'; "
		"base-uri 'none'; "
		"object-src 'none'"
	)
