frappe.ui.form.on("Production Size Breakdown", {
	refresh(frm) {
		set_breakdown_sizes(frm);
		render_matrix(frm);
	},
	size_run: set_breakdown_sizes,
});

async function render_matrix(frm) {
	const field = frm.fields_dict.matrix_html;
	if (!field || !frappe.garment_breakdown || frm.is_new()) {
		field && field.$wrapper.empty();
		return;
	}
	const ui = frappe.garment_breakdown;
	ui.ensure_style();
	const data = await frappe.xcall("garment_measurement.breakdown.get_breakdown", {
		production_order_name: frm.doc.production_order,
	});
	let mode = "customer";
	const draw = () => {
		field.$wrapper.html(`<div class="gm-bd">${ui.tabs_html(mode)}${ui.warnings_html(data)}`
			+ `${ui.matrix_html(data, mode)}${ui.meta_html(data)}</div>`);
		field.$wrapper.find("[data-mode]").on("click", function () { mode = $(this).data("mode"); draw(); });
	};
	draw();
	if (data.can_edit) {
		frm.add_custom_button(__("Edit Breakdown"), () => ui.open_editor(frm.doc.production_order, data, () => frm.reload_doc()));
	}
}

async function set_breakdown_sizes(frm) {
	const rule = frm.doc.size_run;
	const grid = frm.get_field("quantities").grid;
	grid.update_docfield_property("size_code", "options", []);
	if (!rule) return;
	const choices = await frappe.xcall("garment_measurement.breakdown.get_run_sizes", { size_run: rule });
	if (frm.doc.size_run === rule) {
		grid.update_docfield_property("size_code", "options", choices);
	}
}
