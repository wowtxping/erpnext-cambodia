import frappe

frappe.init(site="erp.example.com", sites_path=".")
frappe.connect()
frappe.set_user("Administrator")

NAME = "QC reference fields null guard"
SCRIPT = """# ERPNext 16.54 Quality Inspection.update_qc_reference() does
#   doctype = self.reference_type + " Item"
# and crashes with TypeError when reference_type is NULL (fresh docs).
# Our QIs often have no reference at all, so normalise NULL -> "" before save.
if doc.get("reference_type") is None:
    doc.reference_type = ""
if doc.get("reference_name") is None:
    doc.reference_name = ""
if doc.get("item_code") is None:
    doc.item_code = ""
"""

if frappe.db.exists("Server Script", NAME):
    s = frappe.get_doc("Server Script", NAME)
else:
    s = frappe.new_doc("Server Script")
    s.name = NAME
    s.script_type = "DocType Event"
    s.reference_doctype = "Quality Inspection"
    s.doctype_event = "Before Save"
s.script = SCRIPT
s.disabled = 0
s.save(ignore_permissions=True)
frappe.db.commit()
frappe.clear_cache()
print("script:", s.name, "| event:", s.doctype_event, "| disabled:", s.disabled)
print("stock setting:", frappe.db.get_single_value("Stock Settings", "action_if_quality_inspection_is_not_submitted"))
frappe.destroy()
