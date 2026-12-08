import frappe, json

frappe.init(site="erp.example.com", sites_path=".")
frappe.connect()
frappe.set_user("Administrator")

# 1) list columns: drop report_date, keep 验货时间
lvs = frappe.get_doc("List View Settings", "Quality Inspection")
flds = json.loads(lvs.fields or "[]")
before = [f.get("fieldname") for f in flds]
flds = [f for f in flds if f.get("fieldname") != "report_date"]
for f in flds:
    if f.get("fieldname") == "inspection_datetime":
        f["label"] = "验货时间"
        f["width"] = 160
lvs.fields = json.dumps(flds, ensure_ascii=False)
lvs.save(ignore_permissions=True)

# 2) list CSS: point the fixed-width rule at inspection_datetime
cs = frappe.get_doc("Client Script", "Quality Inspection: list colours")
s = cs.script
n1 = s.count('data-fieldname="report_date"')
s = s.replace('data-fieldname="report_date"', 'data-fieldname="inspection_datetime"')
s = s.replace('138px', '160px')
cs.script = s
cs.save(ignore_permissions=True)

frappe.db.commit()
frappe.clear_cache()
print("columns before:", before)
print("columns after :", [f.get("fieldname") for f in flds])
print("css rule replacements:", n1)
frappe.destroy()
