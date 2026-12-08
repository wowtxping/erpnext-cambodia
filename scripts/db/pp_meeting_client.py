import frappe

frappe.init(site="erp.example.com", sites_path=".")
frappe.connect()
frappe.set_user("Administrator")

def add_field(fieldname, label, fieldtype, **kw):
    if frappe.db.exists("Custom Field", {"dt": "Quality Inspection", "fieldname": fieldname}):
        return
    d = frappe.new_doc("Custom Field")
    d.dt = "Quality Inspection"
    d.fieldname = fieldname
    d.label = label
    d.fieldtype = fieldtype
    for k, v in kw.items():
        setattr(d, k, v)
    d.insert(ignore_permissions=True)

add_field("host_signature", "主持人签名 Host Signature", "Attach Image", insert_after="meeting_attendees",
          depends_on="eval:doc.record_type=='产前会 Pre-Production Meeting'")
add_field("host_signed_on", "主持人签名时间 Host Signed On", "Datetime", read_only=1,
          insert_after="host_signature", depends_on="eval:doc.record_type=='产前会 Pre-Production Meeting'")

JS = r'''
frappe.provide("qc_pp");

qc_pp.is_meeting = function (frm) {
	return frm.doc.record_type === "产前会 Pre-Production Meeting";
};

qc_pp.toggle = function (frm) {
	var on = qc_pp.is_meeting(frm);
	["checklist_section", "checklist", "defect_log", "size_chart_section", "size_chart_images",
	 "specification_details", "readings"].forEach(function (f) {
		if (frm.fields_dict[f]) frm.toggle_display(f, !on);
	});
	["pp_section", "meeting_datetime", "meeting_place", "meeting_host", "meeting_attendees",
	 "pp_photos_section", "sample_photos", "pp_minutes_section", "meeting_minutes",
	 "host_signature", "host_signed_on"].forEach(function (f) {
		if (frm.fields_dict[f]) frm.toggle_display(f, on);
	});
};

qc_pp.upload = function (dataurl, filename) {
	return new Promise(function (resolve, reject) {
		var arr = dataurl.split(","), mime = arr[0].match(/:(.*?);/)[1];
		var bstr = atob(arr[1]), n = bstr.length, u8 = new Uint8Array(n);
		while (n--) u8[n] = bstr.charCodeAt(n);
		var blob = new Blob([u8], { type: mime });
		var fd = new FormData();
		fd.append("file", blob, filename);
		fd.append("is_private", "0");
		fd.append("folder", "Home");
		fetch("/api/method/upload_file", {
			method: "POST",
			headers: { "X-Frappe-CSRF-Token": frappe.csrf_token, "Accept": "application/json" },
			body: fd
		}).then(function (r) { return r.json(); }).then(function (r) {
			if (r.message && r.message.file_url) resolve(r.message.file_url);
			else reject(r);
		}).catch(reject);
	});
};

qc_pp.sign_dialog = function (title, cb) {
	var d = new frappe.ui.Dialog({ title: title, size: "large", fields: [{ fieldtype: "HTML", fieldname: "pad" }] });
	var $w = d.fields_dict.pad.$wrapper;
	$w.html(
		'<div style="font-size:13px;color:#6b6b6b;margin-bottom:6px">' + __("请用触屏或鼠标签名 / Please sign") + "</div>" +
		'<canvas id="pp-sign-canvas" style="width:100%;height:40vh;min-height:240px;background:#fff;border:2px dashed #c3ccd6;border-radius:10px;touch-action:none;cursor:crosshair"></canvas>' +
		'<div style="display:flex;gap:10px;justify-content:flex-end;margin-top:12px">' +
		'<button class="btn btn-default" id="pp-sign-clear">' + __("清除 Clear") + "</button>" +
		'<button class="btn btn-primary" id="pp-sign-done">' + __("完成 Done") + "</button></div>"
	);
	var c = $w.find("#pp-sign-canvas")[0], ctx = c.getContext("2d");
	var drawing = false, drawn = false;
	function fit() {
		var r = c.getBoundingClientRect();
		var img = c.width ? ctx.getImageData(0, 0, c.width, c.height) : null;
		c.width = Math.round(r.width * 2); c.height = Math.round(r.height * 2);
		ctx.scale(2, 2); ctx.lineWidth = 2.2; ctx.lineCap = "round"; ctx.lineJoin = "round"; ctx.strokeStyle = "#111";
		if (img) ctx.putImageData(img, 0, 0);
	}
	setTimeout(fit, 60);
	function pt(e) { var r = c.getBoundingClientRect(); var t = e.touches ? e.touches[0] : e; return [t.clientX - r.left, t.clientY - r.top]; }
	c.addEventListener("mousedown", function (e) { drawing = true; drawn = true; var p = pt(e); ctx.beginPath(); ctx.moveTo(p[0], p[1]); });
	c.addEventListener("mousemove", function (e) { if (!drawing) return; var p = pt(e); ctx.lineTo(p[0], p[1]); ctx.stroke(); });
	window.addEventListener("mouseup", function () { drawing = false; });
	c.addEventListener("touchstart", function (e) { e.preventDefault(); drawing = true; drawn = true; var p = pt(e); ctx.beginPath(); ctx.moveTo(p[0], p[1]); }, { passive: false });
	c.addEventListener("touchmove", function (e) { if (!drawing) return; e.preventDefault(); var p = pt(e); ctx.lineTo(p[0], p[1]); ctx.stroke(); }, { passive: false });
	c.addEventListener("touchend", function () { drawing = false; });
	$w.on("click", "#pp-sign-clear", function () { ctx.clearRect(0, 0, c.width, c.height); drawn = false; });
	$w.on("click", "#pp-sign-done", function () {
		if (!drawn) { frappe.msgprint(__("请先签名")); return; }
		d.hide();
		cb(c.toDataURL("image/png"));
	});
	d.show();
};

qc_pp.add_photo = function (frm) {
	var input = document.createElement("input");
	input.type = "file"; input.accept = "image/*"; input.capture = "environment";
	input.onchange = function () {
		var f = input.files && input.files[0];
		if (!f) return;
		frappe.show_alert({ message: __("上传中 Uploading…"), indicator: "blue" });
		var fd = new FormData();
		fd.append("file", f, f.name); fd.append("is_private", "0"); fd.append("folder", "Home");
		fetch("/api/method/upload_file", {
			method: "POST",
			headers: { "X-Frappe-CSRF-Token": frappe.csrf_token, "Accept": "application/json" },
			body: fd
		}).then(function (r) { return r.json(); }).then(function (r) {
			if (!r.message || !r.message.file_url) { frappe.msgprint(__("上传失败")); return; }
			frm.add_child("sample_photos", { photo: r.message.file_url });
			frm.refresh_field("sample_photos");
			frm.dirty();
		});
	};
	input.click();
};

qc_pp.host_sign = function (frm) {
	qc_pp.sign_dialog(__("主持人签名 Host Signature"), function (dataurl) {
		qc_pp.upload(dataurl, "pp-host-" + (frm.doc.name || "new") + ".png").then(function (url) {
			frm.set_value("host_signature", url);
			frm.set_value("host_signed_on", frappe.datetime.now_datetime());
			frm.save();
		});
	});
};

qc_pp.attendee_sign = function (frm) {
	var rows = frm.doc.meeting_attendees || [];
	if (!rows.length) { frappe.msgprint(__("请先添加参会人")); return; }
	var html = '<div style="display:flex;flex-direction:column;gap:8px">';
	rows.forEach(function (r) {
		html += '<div style="display:flex;align-items:center;gap:10px;border:1px solid #e2e2e2;border-radius:8px;padding:8px 10px">' +
			'<div style="flex:1"><b>' + (r.position || "") + "</b>" +
			(r.attendee_name ? ' <span style="color:#6b6b6b">' + r.attendee_name + "</span>" : "") + "</div>" +
			(r.signature ? '<img src="' + r.signature + '" style="height:38px;width:auto">' : "") +
			'<button class="btn btn-sm btn-primary qc-att-sign" data-row="' + r.name + '">' +
			(r.signature ? __("重签") : __("签名")) + "</button></div>";
	});
	html += "</div>";
	var d = new frappe.ui.Dialog({ title: __("参会人签名 Attendee Signatures"), size: "large", fields: [{ fieldtype: "HTML", fieldname: "body" }] });
	d.fields_dict.body.$wrapper.html(html);
	d.fields_dict.body.$wrapper.on("click", ".qc-att-sign", function () {
		var rowname = $(this).attr("data-row");
		var row = (frm.doc.meeting_attendees || []).find(function (x) { return x.name === rowname; });
		d.hide();
		qc_pp.sign_dialog(__("签名 Sign") + " · " + (row ? row.position : ""), function (dataurl) {
			qc_pp.upload(dataurl, "pp-" + rowname + ".png").then(function (url) {
				frappe.model.set_value("QC Meeting Attendee", rowname, "signature", url);
				frappe.model.set_value("QC Meeting Attendee", rowname, "signed_on", frappe.datetime.now_datetime());
				frm.refresh_field("meeting_attendees");
			});
		});
	});
	d.show();
};

qc_pp.setup = function (frm) {
	qc_pp.toggle(frm);
	if (!qc_pp.is_meeting(frm) || frm.doc.docstatus === 2) return;
	if (!frm.__pp_buttons) {
		frm.__pp_buttons = true;
		frm.add_custom_button(__("拍照 添加样衣照片 Add Sample Photo"), function () { qc_pp.add_photo(frm); });
		frm.add_custom_button(__("主持人签名 Host Sign"), function () { qc_pp.host_sign(frm); });
		frm.add_custom_button(__("参会人签名 Attendee Sign"), function () { qc_pp.attendee_sign(frm); });
	}
};

frappe.ui.form.on("Quality Inspection", {
	refresh: function (frm) { qc_pp.setup(frm); },
	record_type: function (frm) { qc_pp.toggle(frm); qc_pp.setup(frm); }
});
'''

NAME = "Quality Inspection: pre-production meeting"
if frappe.db.exists("Client Script", NAME):
    cs = frappe.get_doc("Client Script", NAME)
else:
    cs = frappe.new_doc("Client Script")
    cs.name = NAME
    cs.dt = "Quality Inspection"
    cs.view = "Form"
cs.script = JS
cs.enabled = 1
cs.save(ignore_permissions=True)

frappe.db.commit()
frappe.clear_cache()
print("fields:", [f for f in ("host_signature", "host_signed_on") if frappe.db.exists("Custom Field", {"dt": "Quality Inspection", "fieldname": f})])
print("script bytes:", len(JS))
frappe.destroy()
