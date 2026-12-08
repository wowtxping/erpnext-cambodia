import frappe

frappe.init(site="erp.example.com", sites_path=".")
frappe.connect()
frappe.set_user("Administrator")

NAME = "QC own reports only"
SCRIPT = '''user = frappe.session.user
roles = set(r.role for r in frappe.get_all("Has Role", filters={"parent": user}, fields=["role"]))

# supervisors / managers / auditors keep full visibility
if user == "Administrator" or roles & {"System Manager", "Quality Manager", "General Manager", "GM Viewer"}:
    conditions = ""
else:
    full_name = frappe.db.get_value("User", user, "full_name") or ""
    conditions = (
        "(`tabQuality Inspection`.`owner` = " + frappe.db.escape(user)
        + " or ifnull(`tabQuality Inspection`.`qc_inspector`, '') = " + frappe.db.escape(full_name) + ")"
    )
'''

if frappe.db.exists("Server Script", NAME):
    s = frappe.get_doc("Server Script", NAME)
else:
    s = frappe.new_doc("Server Script")
    s.name = NAME
    s.script_type = "Permission Query"
    s.reference_doctype = "Quality Inspection"
s.script = SCRIPT
s.disabled = 0
s.save(ignore_permissions=True)
frappe.db.commit()
frappe.clear_cache()

print("script:", s.name, "| type:", s.script_type)
for u in ("user5@example.com", "user6@example.com", "user7@example.com",
          "user1@example.com", "user2@example.com"):
    frappe.set_user(u)
    try:
        n = len(frappe.get_list("Quality Inspection", fields=["name"], limit=0))
    except Exception as e:
        n = "ERR " + str(e)[:40]
    print(u, "->", n)
frappe.destroy()
