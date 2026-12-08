(function () {
	"use strict";

	frappe.ui.form.on("Production Order", {
		refresh(frm) {
			if (frm.is_new() || !frm.doc.name) return;
			const grp = __("纱线管理");
			frm.add_custom_button(__("纱线接收"), () => frappe.new_doc("Yarn Receipt", { production_order: frm.doc.name }), grp);
			frm.add_custom_button(
				__("缸差对色表"),
				() => {
					frappe
						.xcall("yarn_management.yarn_management.doctype.yarn_shade_lot_card.yarn_shade_lot_card.get_or_create_shade_card", {
							production_order: frm.doc.name,
						})
						.then((name) => name && frappe.set_route("Form", "Yarn Shade Lot Card", name));
				},
				grp
			);
			frm.add_custom_button(
				__("纱线看板"),
				() => {
					frappe.route_options = { style_no: frm.doc.style_no || frm.doc.name };
					frappe.set_route("yarn-dashboard");
				},
				grp
			);
		},
	});
})();
