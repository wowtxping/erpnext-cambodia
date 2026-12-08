import frappe

frappe.init(site="erp.example.com", sites_path=".")
frappe.connect()
frappe.set_user("Administrator")

# ---- grid (defect rows in the QI form) ----
cs = frappe.get_doc("Client Script", "Quality Inspection: tablet grid")
s = cs.script

old = '''	var zh = (r && r.defect_name_zh) || "";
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

new = '''	var zh = (r && r.defect_name_zh) || "";
	var en = (r && r.defect_name_en) || "";
	var kh = (r && r.defect_name_kh) || "";
	return (
		'<div style="font-size:10px;color:#8a8a8a;line-height:1.1;letter-spacing:.3px">' + value + "</div>" +
		'<div style="line-height:1.3;margin-top:1px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#1f272e">' +
		'<span style="font-size:12px;font-weight:600">' + (zh || "&nbsp;") + "</span>" +
		(en ? '<span style="font-size:12px;font-weight:600;margin-left:6px">' + en + "</span>" : "") +
		"</div>" +
		(kh ? '<div style="font-size:12px;font-weight:600;color:#1f272e;line-height:1.3;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">' + kh + "</div>" : "")
	);'''

assert old in s, "grid block not found"
cs.script = s.replace(old, new)
cs.save(ignore_permissions=True)

# ---- picker cards ----
pk = frappe.get_doc("Client Script", "Quality Inspection: defect by grade")
p = pk.script

old_css = """'.qc-item .qc-item-code{font-weight:700;font-size:10.5px;color:#444;line-height:1.1}' +
		'.qc-item .qc-item-name{font-size:14px;font-weight:600;line-height:1.2;margin:1px 0}' +
		'.qc-item .qc-item-en{font-size:10.5px;color:#666;line-height:1.2}' +
		'.qc-item .qc-item-kh{font-size:10.5px;color:#8a8a8a;line-height:1.25}' +"""

new_css = """'.qc-item .qc-item-code{font-weight:600;font-size:10px;color:#8a8a8a;line-height:1.1;letter-spacing:.3px}' +
		'.qc-item .qc-item-name{font-size:12.5px;font-weight:600;color:#1f272e;line-height:1.3;margin:1px 0 0}' +
		'.qc-item .qc-item-en{font-size:12.5px;font-weight:600;color:#1f272e;line-height:1.3}' +
		'.qc-item .qc-item-kh{font-size:12.5px;font-weight:600;color:#1f272e;line-height:1.35}' +"""

assert old_css in p, "picker css block not found"
p = p.replace(old_css, new_css)
p = p.replace("padding:6px 9px;min-height:52px", "padding:7px 9px;min-height:56px")
pk.script = p
pk.save(ignore_permissions=True)

frappe.db.commit()
frappe.clear_cache()
print("grid updated:", "font-size:12px;font-weight:600" in cs.script)
print("picker updated:", "12.5px" in p and "#1f272e" in p)
frappe.destroy()
