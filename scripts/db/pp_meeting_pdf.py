import frappe

frappe.init(site="erp.example.com", sites_path=".")
frappe.connect()
frappe.set_user("Administrator")

# 1. drop the leftover Add Defect button in meeting mode
cs = frappe.get_doc("Client Script", "Quality Inspection: pre-production meeting")
s = cs.script
old = '''	if (!frm.__pp_buttons) {'''
new = '''	frm.remove_custom_button && frm.remove_custom_button(__("添加疵点 Add Defect"));
	if (!frm.__pp_buttons) {'''
if old in s and "remove_custom_button" not in s:
    s = s.replace(old, new, 1)
    cs.script = s
    cs.save(ignore_permissions=True)
    print("patched button removal")

# 2. build sample PDF
from frappe.utils.pdf import get_pdf
html = frappe.get_print("Quality Inspection", "MAT-QA-2026-00095", print_format="QC 产前会记录（毛衫）")
pdf = get_pdf(html)
out = "/tmp/pp_meeting_sample.pdf"
open(out, "wb").write(pdf)
print("pdf bytes:", len(pdf))

frappe.db.commit()
frappe.clear_cache()
frappe.destroy()
