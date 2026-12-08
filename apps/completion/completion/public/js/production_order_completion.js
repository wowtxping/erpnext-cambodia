(function () {
	"use strict";

	frappe.ui.form.on("Production Order", {
		refresh(frm) {
			if (frm.is_new() || !frm.doc.name) return;
			const requestedPo = frm.doc.name;
			frappe
				.xcall("completion.completion.doctype.completion_order.completion_order.get_production_order_defaults", {
					production_order: requestedPo,
				})
				.then((res) => {
					if (!res || frm.doc.name !== requestedPo) return;
					if (res.existing_completion_order) {
						if (res.can_open_completion) {
							frm.add_custom_button(__("查看完工单"), () => {
								frappe.set_route("Form", "Completion Order", res.existing_completion_order);
							});
						}
					} else if (res.can_create) {
						frm.add_custom_button(__("新建完工单 ({0})", [res.start_department]), () => {
							frappe.new_doc("Completion Order", {
								production_order: frm.doc.name,
							});
						});
					}
				})
				.catch(() => {
					// Ignore if user has no Completion permission
				});
		},
	});
})();
