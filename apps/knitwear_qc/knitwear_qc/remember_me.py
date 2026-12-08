import frappe
from frappe.sessions import get_expiry_in_seconds

REMEMBER_ME_EXPIRY = "8760:00:00"
REMEMBER_ME_SYSTEM_SESSION_EXPIRY = "8760:00"
DEFAULT_NON_REMEMBER_EXPIRY = "170:00:00"
_TRUE_VALUES = {"1", "true", "yes", "on"}


def parse_remember_me(raw):
	"""Parse a remember_me flag into True, False, or None when omitted/empty."""
	if raw is None:
		return None
	if isinstance(raw, bool):
		return raw
	if isinstance(raw, (int, float)):
		return bool(raw)
	text = str(raw).strip().lower()
	if not text:
		return None
	return text in _TRUE_VALUES


def on_session_creation(login_manager=None):
	"""Persist remember_me state and extend session TTL when requested at login."""
	user = getattr(login_manager, "user", None) or getattr(getattr(frappe, "session", None), "user", None)
	if not user or user == "Guest":
		return

	session_obj = getattr(frappe.local, "session_obj", None)
	if not session_obj:
		return

	form_dict = getattr(frappe, "form_dict", None) or {}
	remember = parse_remember_me(form_dict.get("remember_me"))

	data_wrapper = getattr(session_obj, "data", None)
	if data_wrapper is None:
		return

	if isinstance(data_wrapper, dict):
		session_data = data_wrapper.get("data")
	else:
		session_data = getattr(data_wrapper, "data", None)

	if not isinstance(session_data, dict):
		session_data = frappe._dict() if hasattr(frappe, "_dict") else {}
		if isinstance(data_wrapper, dict):
			data_wrapper["data"] = session_data
		else:
			data_wrapper.data = session_data

	if remember is None:
		# Logins that never sent the flag (API/script logins) must not inherit the
		# 1-year site-wide expiry that exists only for Remember Me. The sid cookie
		# is left untouched because no remember_me preference is recorded.
		session_data["session_expiry"] = DEFAULT_NON_REMEMBER_EXPIRY
	else:
		session_data["remember_me"] = 1 if remember else 0
		session_data["session_expiry"] = REMEMBER_ME_EXPIRY if remember else DEFAULT_NON_REMEMBER_EXPIRY

	session_obj.update(force=True)


def apply_remember_me_cookie(response=None, request=None):
	"""Adjust sid cookie persistence to match session remember_me preference."""
	local_session = getattr(frappe.local, "session", None)
	if not local_session:
		return

	user = getattr(getattr(frappe, "session", None), "user", None)
	if not user and isinstance(local_session, dict):
		user = local_session.get("user")
	if not user or user == "Guest":
		return

	cookie_manager = getattr(frappe.local, "cookie_manager", None)
	cookies = getattr(cookie_manager, "cookies", None) if cookie_manager else None
	if not isinstance(cookies, dict) or "sid" not in cookies:
		return

	sid_cookie = cookies["sid"]
	if not isinstance(sid_cookie, dict):
		return

	if isinstance(local_session, dict):
		session_data = local_session.get("data")
	else:
		session_data = getattr(local_session, "data", None)

	if not isinstance(session_data, dict) or "remember_me" not in session_data:
		return

	remember = parse_remember_me(session_data.get("remember_me"))
	if remember is None:
		return

	if remember:
		sid_cookie["max_age"] = get_expiry_in_seconds(REMEMBER_ME_EXPIRY)
		sid_cookie["expires"] = None
	else:
		sid_cookie["max_age"] = None
		sid_cookie["expires"] = None
