// 签名按合适大小显示：最宽 320px、最高 160px，手机上不超过屏幕宽度（旧的大图也一样）
frappe.ui.form.on("Transit Shipment", {
	setup() {
		if (document.getElementById("tw-shipment-sig-css")) return;
		$(`<style id="tw-shipment-sig-css">
			.frappe-control[data-fieldtype="Signature"] .signature-display { overflow: hidden; }
			.frappe-control[data-fieldtype="Signature"] .signature-display img.attach-image-display {
				display: block; width: auto; height: auto; max-width: min(100%, 320px); max-height: 160px;
				object-fit: contain; background: #fff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 4px; }
		</style>`).appendTo("head");
	},
});
