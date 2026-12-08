// 收片单：草稿要收片人在下方签名后才能提交；签名按合适大小显示（最宽 320px、最高 160px）
frappe.ui.form.on("Transit Piece Arrival", {
	setup() {
		if (document.getElementById("tw-shipment-sig-css")) return;
		$(`<style id="tw-shipment-sig-css">
			.frappe-control[data-fieldtype="Signature"] .signature-display { overflow: hidden; }
			.frappe-control[data-fieldtype="Signature"] .signature-display img.attach-image-display {
				display: block; width: auto; height: auto; max-width: min(100%, 320px); max-height: 160px;
				object-fit: contain; background: #fff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 4px; }
		</style>`).appendTo("head");
	},
	refresh(frm) {
		if (frm.doc.docstatus === 0 && !frm.is_new()) {
			frm.set_intro(__("草稿，还没签字：请在下方「收片人签名」签字，保存后点「提交」。"), "orange");
		} else {
			frm.set_intro("");
		}
	},
	before_submit(frm) {
		if (!frm.doc.receiver_signature) {
			frm.scroll_to_field("receiver_signature");
			frappe.throw(__("请先在「收片人签名」签字再提交"));
		}
	},
});
