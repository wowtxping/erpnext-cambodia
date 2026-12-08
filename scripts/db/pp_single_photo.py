import frappe

frappe.init(site="erp.example.com", sites_path=".")
frappe.connect()
frappe.set_user("Administrator")

# 1. single sample photo field
if not frappe.db.exists("Custom Field", {"dt": "Quality Inspection", "fieldname": "sample_photo"}):
    d = frappe.new_doc("Custom Field")
    d.dt = "Quality Inspection"
    d.fieldname = "sample_photo"
    d.label = "样衣照片 Sample Photo"
    d.fieldtype = "Attach Image"
    d.insert_after = "pp_photos_section"
    d.depends_on = "eval:doc.record_type=='产前会 Pre-Production Meeting'"
    d.insert(ignore_permissions=True)
    print("sample_photo added")

# hide the old multi-photo table
cf = frappe.get_doc("Custom Field", {"dt": "Quality Inspection", "fieldname": "sample_photos"})
if not cf.hidden:
    cf.hidden = 1
    cf.save(ignore_permissions=True)
    print("sample_photos hidden")
sec = frappe.get_doc("Custom Field", {"dt": "Quality Inspection", "fieldname": "pp_photos_section"})
if not sec.hidden:
    sec.hidden = 1
    sec.save(ignore_permissions=True)
    print("pp_photos_section hidden")

# 2. client script: single photo
cs = frappe.get_doc("Client Script", "Quality Inspection: pre-production meeting")
s = cs.script
s = s.replace('''			frm.add_child("sample_photos", { photo: r.message.file_url });
			frm.refresh_field("sample_photos");
			frm.dirty();''',
'''			frm.set_value("sample_photo", r.message.file_url);
			frm.dirty();''')
s = s.replace('__("拍照 添加样衣照片 Add Sample Photo")', '__("拍照 样衣照片 Sample Photo")')
s = s.replace('"sample_photos", "pp_minutes_section"', '"sample_photo", "pp_minutes_section"')
s = s.replace('"pp_photos_section", "sample_photos", ', '"sample_photo", ')
cs.script = s
cs.save(ignore_permissions=True)

frappe.db.commit()
frappe.clear_cache()
print("client uses sample_photo:", '"sample_photo"' in s, "| table ref left:", "sample_photos" in s)
frappe.destroy()
