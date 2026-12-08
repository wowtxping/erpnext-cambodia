import frappe

frappe.init(site="erp.example.com", sites_path=".")
frappe.connect()
frappe.set_user("Administrator")

pf = frappe.get_doc("Print Format", "QC 产前会记录（毛衫）")
s = pf.html

fixes = {
    'https://erp.example.comp.photo }}': '{{ frappe.utils.get_url() }}{{ p.photo }}',
    'https://erp.example.coma.signature }}': '{{ frappe.utils.get_url() }}{{ a.signature }}',
    'https://erp.example.comdoc.host_signature }}': '{{ frappe.utils.get_url() }}{{ doc.host_signature }}',
    'https://erp.example.comdoc.qc_signature }}': '{{ frappe.utils.get_url() }}{{ doc.qc_signature }}',
}
for bad, good in fixes.items():
    if bad in s:
        s = s.replace(bad, good)
        print("fixed:", bad[-24:])

pf.html = s
pf.save(ignore_permissions=True)
frappe.db.commit()
frappe.clear_cache()

h = frappe.get_print("Quality Inspection", "MAT-QA-2026-00095", print_format="QC 产前会记录（毛衫）")
import re
for m in re.finditer(r'<img[^>]*src="([^"]+)"', h):
    print("IMG:", m.group(1)[:110])
frappe.destroy()
