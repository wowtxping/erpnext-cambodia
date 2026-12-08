"""Ensure the Completion roles and Role Profiles exist (no User is modified).

User permissions are maintained by hand in ERPNext (User > Roles); this script
only creates the role/profile definitions so they can be assigned.
"""

from __future__ import annotations

import os

import frappe

from knitwear_piece_rate.install import ensure_completion_roles_available


def main() -> None:
	site = os.environ.get("FRAPPE_SITE", "localhost")
	frappe.init(site=site, sites_path=".")
	frappe.connect()
	try:
		ensure_completion_roles_available()
		frappe.db.commit()
		frappe.clear_cache()
		print("SETUP_OK")
	finally:
		frappe.destroy()


if __name__ == "__main__":
	main()
