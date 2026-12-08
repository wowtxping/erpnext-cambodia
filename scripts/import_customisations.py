import json
import os
import sys

import frappe

args = [a for a in sys.argv[1:] if a != "--ignore-errors"]
IGNORE_ERRORS = "--ignore-errors" in sys.argv[1:]
PATH = args[0] if args else "/tmp/customisations.json"
SITE = os.environ.get("FRAPPE_SITE", "localhost")

frappe.init(site=SITE, sites_path=".")
frappe.connect()
frappe.set_user("Administrator")

with open(PATH, encoding="utf-8") as f:
    data = json.load(f)
order = ["Role", "DocType", "Custom Field", "Property Setter", "Custom DocPerm", "QC Defect",
         "Client Script", "Server Script", "Print Format", "Report", "Translation", "Workspace", "Website Settings"]

created = updated = failed = 0
for dt in order:
    if dt == "Website Settings":
        for row in data.get(dt, []):
            try:
                frappe.db.savepoint("import_row")
                doc = frappe.get_doc("Website Settings")
                doc.update(row)
                doc.save(ignore_permissions=True)
                updated += 1
            except Exception as e:
                frappe.db.rollback(save_point="import_row")
                failed += 1
                print("FAIL", dt, str(e)[:160])
        continue

    old_in_fixtures = frappe.flags.in_fixtures
    if dt == "Workspace":
        # Load site customizations without exporting standard app workspaces in developer mode.
        frappe.flags.in_fixtures = True
    rows = list(data.get(dt, []))
    if dt == "DocType":
        rows.sort(key=lambda r: 0 if int(r.get("istable") or 0) else 1)
    for row in rows:
        name = row.get("name")
        if not name:
            continue
        try:
            frappe.db.savepoint("import_row")
            if frappe.db.exists(dt, name):
                doc = frappe.get_doc(dt, name)
                doc.update(row)
                doc.save(ignore_permissions=True)
                updated += 1
            else:
                doc = frappe.get_doc({"doctype": dt, **row})
                doc.insert(ignore_permissions=True, set_name=name)
                created += 1
        except Exception as e:
            frappe.db.rollback(save_point="import_row")
            failed += 1
            print("FAIL", dt, name, str(e)[:160])
    frappe.flags.in_fixtures = old_in_fixtures

frappe.db.commit()
frappe.clear_cache()
print("created:", created, "updated:", updated, "failed:", failed)
frappe.destroy()
if failed and not IGNORE_ERRORS:
    sys.exit(1)
