import frappe, json

frappe.init(site="erp.example.com", sites_path=".")
frappe.connect()
frappe.set_user("Administrator")

DROP = {"inspection_type", "reference_name", "item_code"}

lvs = frappe.get_doc("List View Settings", "Quality Inspection")
flds = json.loads(lvs.fields or "[]")
before = [f.get("fieldname") for f in flds]
flds = [f for f in flds if f.get("fieldname") not in DROP]
for f in flds:
    if f.get("fieldname") == "status_field":
        f["width"] = 70
    if f.get("fieldname") == "supervisor_signature":
        f["width"] = 76
lvs.fields = json.dumps(flds, ensure_ascii=False)
lvs.save(ignore_permissions=True)

cs = frappe.get_doc("Client Script", "Quality Inspection: list colours")
s = cs.script
s = s.replace("flex: 0 0 96px !important; width: 96px !important; min-width: 96px !important; max-width: 96px !important;",
              "flex: 0 0 76px !important; width: 76px !important; min-width: 76px !important; max-width: 76px !important;")
status_rule = ('.qc-list .list-row .list-row-col[data-fieldname="status_field"],\n'
               '.qc-list .list-row-head .list-row-col[data-fieldname="status_field"] '
               "{ flex: 0 0 70px !important; width: 70px !important; min-width: 70px !important; max-width: 70px !important; }\n")
if '[data-fieldname="status_field"]' not in s:
    anchor = '.qc-list .list-row .list-row-col[data-fieldname="supervisor_signature"],'
    s = s.replace(anchor, status_rule + anchor, 1)
cs.script = s
cs.save(ignore_permissions=True)

frappe.db.commit()
frappe.clear_cache()
print("before:", before)
print("after :", [f.get("fieldname") for f in flds])
print("css status rule:", '[data-fieldname="status_field"]' in s, "| 76px:", "76px" in s)
frappe.destroy()
