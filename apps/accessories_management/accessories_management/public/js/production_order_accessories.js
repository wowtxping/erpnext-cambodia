(function () {
	"use strict";

	frappe.ui.form.on("Production Order", {
		refresh(frm) {
			if (frm.is_new() || !frm.doc.name) return;
			const grp = __("辅料管理");
			frm.add_custom_button(
				__("辅料接收"),
				() => {
					frappe.new_doc("Accessory Receipt", { production_order: frm.doc.name });
				},
				grp
			);
			frm.add_custom_button(
				__("辅料确认卡"),
				() => {
					frappe
						.xcall(
							"accessories_management.accessories_management.doctype.accessory_trim_card.accessory_trim_card.get_or_create_trim_card",
							{ production_order: frm.doc.name }
						)
						.then((name) => {
							if (name) frappe.set_route("Form", "Accessory Trim Card", name);
						});
				},
				grp
			);
			frm.add_custom_button(
				__("辅料看板"),
				() => {
					frappe.route_options = { style_no: frm.doc.style_no || frm.doc.name };
					frappe.set_route("accessories-dashboard");
				},
				grp
			);
		},
	});
})();
