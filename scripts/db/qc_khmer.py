import frappe, json

frappe.init(site="erp.example.com", sites_path=".")
frappe.connect()
frappe.set_user("Administrator")

# ---------- 1. custom field ----------
if not frappe.db.exists("Custom Field", {"dt": "QC Defect", "fieldname": "defect_name_kh"}):
    cf = frappe.new_doc("Custom Field")
    cf.dt = "QC Defect"
    cf.fieldname = "defect_name_kh"
    cf.label = "柬埔寨语 Khmer"
    cf.fieldtype = "Data"
    cf.insert_after = "defect_name_en"
    cf.in_list_view = 0
    cf.translatable = 0
    cf.insert(ignore_permissions=True)
    print("field created")

# ---------- 2. khmer data ----------
rows = json.load(open("/tmp/khmer_rows.json"))
n = 0
for r in rows:
    if not frappe.db.exists("QC Defect", r["code"]):
        continue
    frappe.db.set_value("QC Defect", r["code"], "defect_name_kh", r["kh"], update_modified=False)
    n += 1
frappe.db.commit()
print("khmer set:", n)

# ---------- 3. tablet grid html ----------
cs = frappe.get_doc("Client Script", "Quality Inspection: tablet grid")
s = cs.script
s = s.replace('fields: ["name", "defect_name_zh", "defect_name_en", "category"],',
              'fields: ["name", "defect_name_zh", "defect_name_en", "defect_name_kh", "category"],')

old_html = '''	var zh = (r && r.defect_name_zh) || "";
	var en = (r && r.defect_name_en) || "";
	return (
		'<div style="font-size:12px;color:#8a8a8a;line-height:1.15;letter-spacing:.3px">' + value + "</div>" +
		'<div style="line-height:1.3;margin-top:2px">' +
		'<span style="font-size:16px;font-weight:600">' + (zh || "&nbsp;") + "</span>" +
		(en ? '<span style="font-size:13px;color:#6b6b6b;margin-left:7px">' + en + "</span>" : "") +
		"</div>"
	);'''

new_html = '''	var zh = (r && r.defect_name_zh) || "";
	var en = (r && r.defect_name_en) || "";
	var kh = (r && r.defect_name_kh) || "";
	return (
		'<div style="font-size:10.5px;color:#8a8a8a;line-height:1.1;letter-spacing:.3px">' + value + "</div>" +
		'<div style="line-height:1.2;margin-top:1px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">' +
		'<span style="font-size:14px;font-weight:600">' + (zh || "&nbsp;") + "</span>" +
		(en ? '<span style="font-size:10.5px;color:#6b6b6b;margin-left:6px">' + en + "</span>" : "") +
		"</div>" +
		(kh ? '<div style="font-size:10.5px;color:#8a8a8a;line-height:1.2;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">' + kh + "</div>" : "")
	);'''
if old_html in s:
    s = s.replace(old_html, new_html)
    print("grid html patched")
else:
    print("WARN grid html block not found")

old_title = '''		if (meta.defect_name_zh || meta.defect_name_en) {
			label += " · " + (meta.defect_name_zh || "");
			if (meta.defect_name_en) label += " / " + meta.defect_name_en;'''
new_title = '''		if (meta.defect_name_zh || meta.defect_name_en || meta.defect_name_kh) {
			label += " · " + (meta.defect_name_zh || "");
			if (meta.defect_name_en) label += " / " + meta.defect_name_en;
			if (meta.defect_name_kh) label += " / " + meta.defect_name_kh;'''
if old_title in s:
    s = s.replace(old_title, new_title + "\n\t\t}")
    # remove the stray original closing brace that followed
    s = s.replace(new_title + "\n\t\t}\n\t\t}", new_title + "\n\t\t}")
    print("photo title patched")
else:
    print("WARN photo title block not found")
cs.script = s
cs.save(ignore_permissions=True)

# ---------- 4. picker ----------
pk = frappe.get_doc("Client Script", "Quality Inspection: defect by grade")
p = pk.script
old_css = """'.qc-item{text-align:left;padding:10px 12px;min-height:68px;border:1px solid #d1d8dd;' +
		'border-left-width:7px;border-radius:8px;background:#fff;width:100%}' +
		'.qc-item:active{background:#eef4f9}' +
		'.qc-item .qc-item-code{font-weight:700;font-size:13px;color:#444}' +
		'.qc-item .qc-item-name{font-size:17px;font-weight:600;line-height:1.25;margin:2px 0}' +
		'.qc-item .qc-item-en{font-size:12.5px;color:#666}' +"""
new_css = """'.qc-item{text-align:left;padding:6px 9px;min-height:52px;border:1px solid #d1d8dd;' +
		'border-left-width:6px;border-radius:8px;background:#fff;width:100%}' +
		'.qc-item:active{background:#eef4f9}' +
		'.qc-item .qc-item-code{font-weight:700;font-size:10.5px;color:#444;line-height:1.1}' +
		'.qc-item .qc-item-name{font-size:14px;font-weight:600;line-height:1.2;margin:1px 0}' +
		'.qc-item .qc-item-en{font-size:10.5px;color:#666;line-height:1.2}' +
		'.qc-item .qc-item-kh{font-size:10.5px;color:#8a8a8a;line-height:1.25}' +
		'@media (max-width:767px){.qc-picker-grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}}' +"""
if old_css in p:
    p = p.replace(old_css, new_css)
    print("picker css patched")
else:
    print("WARN picker css block not found")

p = p.replace('fields: ["name", "defect_name_zh", "defect_name_en", "category", "process"],',
              'fields: ["name", "defect_name_zh", "defect_name_en", "defect_name_kh", "category", "process"],')
p = p.replace('''return ((r.name || "") + " " + (r.defect_name_zh || "") + " " +
				(r.defect_name_en || "")).toLowerCase().indexOf(q) >= 0;''',
              '''return ((r.name || "") + " " + (r.defect_name_zh || "") + " " +
				(r.defect_name_en || "") + " " + (r.defect_name_kh || "")).toLowerCase().indexOf(q) >= 0;''')
p = p.replace("""'<div class="qc-item-en">' + (r.defect_name_en || "") + "</div>" +
				"</button>\"""",
              """'<div class="qc-item-en">' + (r.defect_name_en || "") + "</div>" +
				(r.defect_name_kh ? '<div class="qc-item-kh">' + r.defect_name_kh + "</div>" : "") +
				"</button>\"""")
pk.script = p
pk.save(ignore_permissions=True)

frappe.db.commit()
frappe.clear_cache()
print("kh field rows:", frappe.db.sql("select count(*) from `tabQC Defect` where ifnull(defect_name_kh,'')<>''")[0][0])
print("picker has kh:", "defect_name_kh" in p, "| grid has kh:", "defect_name_kh" in s)
frappe.destroy()
