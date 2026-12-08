import frappe, re

frappe.init(site="erp.example.com", sites_path=".")
frappe.connect()
frappe.set_user("Administrator")

pf = frappe.get_doc("Print Format", "QC 产前会记录（毛衫）")
s = pf.html
pairs = [
    ("}}p.photo }}", "}}{{ p.photo }}"),
    ("}}a.signature }}", "}}{{ a.signature }}"),
    ("}}doc.host_signature }}", "}}{{ doc.host_signature }}"),
    ("}}doc.qc_signature }}", "}}{{ doc.qc_signature }}"),
]
for bad, good in pairs:
    n = s.count(bad)
    s = s.replace(bad, good)
    print(bad, "->", n)
pf.html = s
pf.save(ignore_permissions=True)
frappe.db.commit()
frappe.clear_cache()

h = frappe.get_print("Quality Inspection", "MAT-QA-2026-00095", print_format="QC 产前会记录（毛衫）")
for m in re.finditer(r'<img[^>]*src="([^"]+)"', h):
    print("IMG:", m.group(1)[:110])
frappe.destroy()
