import frappe

frappe.init(site="erp.example.com", sites_path=".")
frappe.connect()
frappe.set_user("Administrator")

h = frappe.get_print("Quality Inspection", "MAT-QA-2026-00095", print_format="QC 产前会记录（毛衫）")
import re
for m in re.finditer(r'<img[^>]*src="([^"]+)"', h):
    print("IMG:", m.group(1)[:110])

pf = frappe.get_doc("Print Format", "QC 产前会记录（毛衫）")
s = pf.html
s = s.replace("height:190px", "height:150px")
s = s.replace("min-height:110px", "min-height:80px")
s = s.replace(".sec { font-size:12.5px; font-weight:700; margin:10px 0 5px;", ".sec { font-size:12px; font-weight:700; margin:8px 0 4px;")
s = s.replace(".pp { font-family:", ".pp { font-size:11.5px; font-family:")
s = s.replace("padding:8px 10px; min-height:80px; line-height:1.6;", "padding:7px 9px; min-height:80px; line-height:1.5;")
pf.html = s
pf.save(ignore_permissions=True)
frappe.db.commit()
frappe.clear_cache()
print("tuned")
frappe.destroy()
