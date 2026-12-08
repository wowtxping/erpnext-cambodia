import frappe, re

frappe.init(site="erp.example.com", sites_path=".")
frappe.connect()
frappe.set_user("Administrator")

pf = frappe.get_doc("Print Format", "QC 产前会记录（毛衫）")
h = pf.html
fixed = re.sub(r'src="\{\{ ([a-z_.]+) \}\}"', r'src="{{ frappe.utils.get_url() }}\1 }}"', h)
pf.html = fixed
pf.save(ignore_permissions=True)
frappe.db.commit()
frappe.clear_cache()
print("get_url count:", fixed.count("get_url()"))
print("sample:", fixed[fixed.find("<img"):fixed.find("<img") + 90])

from frappe.utils.pdf import get_pdf
html = frappe.get_print("Quality Inspection", "MAT-QA-2026-00095", print_format="QC 产前会记录（毛衫）")
pdf = get_pdf(html)
open("/tmp/pp_meeting_sample.pdf", "wb").write(pdf)
print("pdf bytes:", len(pdf))
frappe.destroy()
