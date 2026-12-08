"""Permission hooks.

The settings Single is only for System Managers. Frappe's generic resource API
does not handle Singles cleanly and raises a 500 before the role check, so deny
guests explicitly here.
"""

from __future__ import annotations

import frappe


def settings_has_permission(doc=None, user=None, permission_type=None):
	user = user or frappe.session.user
	if user == "Guest":
		return False
	return None
