import frappe

frappe.init(site="erp.example.com", sites_path=".")
frappe.connect()
frappe.set_user("Administrator")

def add_field(dt, fieldname, label, fieldtype, **kw):
    if frappe.db.exists("Custom Field", {"dt": dt, "fieldname": fieldname}):
        return
    d = frappe.new_doc("Custom Field")
    d.dt = dt
    d.fieldname = fieldname
    d.label = label
    d.fieldtype = fieldtype
    for k, v in kw.items():
        setattr(d, k, v)
    d.insert(ignore_permissions=True)

# ---- child doctypes ----
if not frappe.db.exists("DocType", "QC Meeting Attendee"):
    frappe.get_doc({
        "doctype": "DocType", "name": "QC Meeting Attendee", "module": "Quality Management",
        "custom": 1, "istable": 1, "editable_grid": 1,
        "fields": [
            {"fieldname": "position", "fieldtype": "Data", "label": "职位 Position", "in_list_view": 1, "columns": 4, "reqd": 1},
            {"fieldname": "attendee_name", "fieldtype": "Data", "label": "姓名 Name", "in_list_view": 1, "columns": 3},
            {"fieldname": "signature", "fieldtype": "Attach Image", "label": "签名 Signature", "in_list_view": 1, "columns": 2},
            {"fieldname": "signed_on", "fieldtype": "Datetime", "label": "签名时间 Signed On", "read_only": 1},
        ],
    }).insert(ignore_permissions=True)

if not frappe.db.exists("DocType", "QC Sample Photo"):
    frappe.get_doc({
        "doctype": "DocType", "name": "QC Sample Photo", "module": "Quality Management",
        "custom": 1, "istable": 1, "editable_grid": 1,
        "fields": [
            {"fieldname": "photo", "fieldtype": "Attach Image", "label": "样衣照片 Sample Photo", "in_list_view": 1, "columns": 4},
            {"fieldname": "caption", "fieldtype": "Data", "label": "说明 Caption", "in_list_view": 1, "columns": 4},
        ],
    }).insert(ignore_permissions=True)

# ---- QI fields ----
add_field("Quality Inspection", "record_type", "记录类型 Record Type", "Select",
          options="验货 Inspection\n产前会 Pre-Production Meeting", default="验货 Inspection",
          in_list_view=0, insert_after="inspection_stage")

add_field("Quality Inspection", "pp_section", "产前会 Pre-Production Meeting", "Section Break",
          insert_after="report_section", collapsible=1, depends_on="eval:doc.record_type=='产前会 Pre-Production Meeting'")
add_field("Quality Inspection", "meeting_datetime", "会议时间 Meeting Time", "Datetime",
          insert_after="pp_section", depends_on="eval:doc.record_type=='产前会 Pre-Production Meeting'")
add_field("Quality Inspection", "meeting_place", "会议地点 Venue", "Data",
          insert_after="meeting_datetime", depends_on="eval:doc.record_type=='产前会 Pre-Production Meeting'")
add_field("Quality Inspection", "meeting_host", "主持人 Host", "Data",
          insert_after="meeting_place", depends_on="eval:doc.record_type=='产前会 Pre-Production Meeting'")
add_field("Quality Inspection", "meeting_attendees", "参会人 Attendees", "Table",
          options="QC Meeting Attendee", insert_after="meeting_host",
          depends_on="eval:doc.record_type=='产前会 Pre-Production Meeting'")

add_field("Quality Inspection", "pp_photos_section", "样衣照片 Sample Photos", "Section Break",
          insert_after="meeting_attendees", depends_on="eval:doc.record_type=='产前会 Pre-Production Meeting'")
add_field("Quality Inspection", "sample_photos", "样衣照片", "Table",
          options="QC Sample Photo", insert_after="pp_photos_section",
          depends_on="eval:doc.record_type=='产前会 Pre-Production Meeting'")

add_field("Quality Inspection", "pp_minutes_section", "会议记录 Meeting Minutes", "Section Break",
          insert_after="sample_photos", depends_on="eval:doc.record_type=='产前会 Pre-Production Meeting'")
add_field("Quality Inspection", "meeting_minutes", "会议记录 Meeting Minutes", "Long Text",
          insert_after="pp_minutes_section", depends_on="eval:doc.record_type=='产前会 Pre-Production Meeting'")

frappe.db.commit()
frappe.clear_cache()
m = frappe.get_meta("Quality Inspection")
print("new fields:", [f.fieldname for f in m.fields if f.fieldname in
      ("record_type","pp_section","meeting_datetime","meeting_place","meeting_host",
       "meeting_attendees","pp_photos_section","sample_photos","pp_minutes_section","meeting_minutes")])
print("children:", frappe.db.exists("DocType","QC Meeting Attendee"), frappe.db.exists("DocType","QC Sample Photo"))
frappe.destroy()
