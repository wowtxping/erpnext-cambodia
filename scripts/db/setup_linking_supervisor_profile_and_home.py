"""Idempotently apply Role Profile '部门主管', custom Workspace '缝盘主管', and assign target supervisors."""

from __future__ import annotations

import os

import frappe

from knitwear_piece_rate.install import ensure_department_supervisor_profile_and_home


def main() -> None:
	site = os.environ.get("FRAPPE_SITE", "localhost")
	frappe.init(site=site, sites_path=".")
	frappe.connect()
	try:
		ensure_department_supervisor_profile_and_home()
		frappe.db.commit()
		frappe.clear_cache()
		print("SETUP_OK")
	finally:
		frappe.destroy()


if __name__ == "__main__":
	main()
