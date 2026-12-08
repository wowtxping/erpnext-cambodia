"""Make every Language record start the week on Monday.

Frappe's "this week" Timespan (and every date picker) uses
Language.first_day_of_the_week and falls back to Sunday when it is empty.
On a Sunday that makes "this week" = today..next Saturday, so a list filtered by
"this week" looks empty. Run after a fresh site/restore to pin Monday.

Usage (inside the backend container, from the bench sites dir):
    FRAPPE_SITE=<site> /home/frappe/frappe-bench/env/bin/python \
        /workspace/scripts/db/set_week_start_monday.py
"""
from __future__ import annotations

import os

import frappe

SITE = os.environ.get("FRAPPE_SITE", "erp.example.com")
WEEK_START = "Monday"


def main() -> None:
    frappe.init(site=SITE, sites_path=".")
    frappe.connect()
    updated = 0
    for name in frappe.get_all("Language", pluck="name"):
        if (frappe.db.get_value("Language", name, "first_day_of_the_week") or "") != WEEK_START:
            frappe.db.set_value("Language", name, "first_day_of_the_week", WEEK_START, update_modified=False)
            updated += 1
    frappe.db.commit()
    frappe.clear_cache()
    print(f"week start = {WEEK_START} on {updated} language record(s) for {SITE}")


if __name__ == "__main__":
    main()
