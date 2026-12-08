frappe.ui.form.on("Garment Size Chart", {
	async refresh(frm) {
		frm.disable_save();
		if (frm.is_new()) {
			frm.add_custom_button(__("Add Size Chart"), () => frappe.garment_size_chart_setup(
				frm.doc.reference_order, name => frappe.set_route("Form", frm.doctype, name),
			));
			return;
		}
		const name = frm.doc.name;
		const data = await frappe.xcall("garment_measurement.size_chart_setup.get_matrix", { name });
		if (frm.doc.name !== name) return;
		if (!frm.doc.is_matrix) {
			frm.add_custom_button(__("Open Style Size Chart"), () => frappe.set_route("Form", frm.doctype, data.matrix));
			return;
		}
		frm.toggle_enable(["size_run", "measurement_unit"], false);
		draw_size_matrix(frm, data);
	},
});

function draw_size_matrix(frm, data) {
	const esc = value => frappe.utils.escape_html(String(value ?? ""));
	const can_edit = frappe.model.can_write(frm.doctype);
	const can_measure = data.sizes.length > 0 && frappe.model.can_create("Garment Measurement Report");
	const open_editor = size => frappe.garment_size_chart_setup(
		frm.doc.reference_order, () => frm.reload_doc(), frm.doc.name, size,
	);
	const columns = data.sizes.map(size => new Map(size.points.map(point => [point.name.toLowerCase(), point])));
	const total = data.sizes.length;
	const table = `
		<style>
			.gm-style-scroll { overflow-x: auto; border: 1px solid var(--border-color); border-radius: 8px; }
			.gm-style-matrix { border-collapse: separate; border-spacing: 0; width: 100%; }
			.gm-style-matrix td, .gm-style-matrix th { padding: 8px; text-align: center; min-width: 80px; border-bottom: 1px solid var(--border-color); }
			.gm-style-matrix th:first-child { position: sticky; inset-inline-start: 0; background: var(--fg-color); text-align: start; min-width: 96px; max-width: 136px; z-index: 1; }
			.gm-style-matrix small { display: block; white-space: nowrap; }
			.gm-style-matrix th .btn { margin-top: 4px; }
		</style>
		<div class="gm-style-scroll">
			<table class="gm-style-matrix" aria-label="${esc(__("Size Matrix"))}">
				<thead><tr>
					<th scope="col">${esc(__("Measurement Points"))}</th>
					${data.sizes.map(size => `<th scope="col">${esc(size.size_code)}<small class="text-muted">${esc(size.unit)}</small>
						${can_edit ? `<button type="button" class="btn btn-xs btn-default" data-edit-size="${esc(size.size_code)}"
							aria-label="${esc(__("Edit Size {0}", [size.size_code]))}">${esc(__("Edit"))}</button>` : ""}</th>`).join("")}
				</tr></thead>
				<tbody>${data.points.map((point, index) => `<tr>
					<th scope="row">${index + 1}. ${esc(point.name)}</th>
					${columns.map(column => {
						const cell = column.get(point.name.toLowerCase());
						if (!cell) return "<td>—</td>";
						const [minus, plus] = cell.tolerance ?? [];
						const tolerance = cell.tolerance ? (minus === plus ? `±${minus}` : `−${minus} / +${plus}`) : "";
						return `<td><strong>${esc(cell.target ?? "—")}</strong>
							${tolerance ? `<small class="text-muted">${esc(tolerance)}</small>` : ""}</td>`;
					}).join("")}
				</tr>`).join("")}</tbody>
			</table>
		</div>`;
	const $wrapper = frm.fields_dict.matrix_display.$wrapper;
	$wrapper.html(`
		<div class="d-flex flex-wrap justify-content-between align-items-center mb-2">
			<h4 class="mb-0">${esc(__("Size Matrix"))} <small class="text-muted">${esc(__("{0} sizes", [total]))}</small></h4>
			<div class="d-flex flex-wrap" style="gap: 6px;">
				${can_measure ? `
					<button type="button" class="btn btn-primary" data-measure-single>${esc(__("Single-Size Measurement"))}</button>
					<button type="button" class="btn btn-default" data-measure-all>${esc(__("All-Size Measurement"))}</button>
				` : ""}
				${can_edit ? `<button type="button" class="btn btn-default" data-add-size>${esc(__("Add Another Size"))}</button>` : ""}
			</div>
		</div>${table}`);
	$wrapper.find("[data-measure-single]").on("click", () => measure_single_chart_size(frm.doc, data.sizes));
	$wrapper.find("[data-measure-all]").on("click", event => measure_all_chart_sizes(frm.doc, event.currentTarget));
	$wrapper.find("[data-add-size]").on("click", () => open_editor());
	$wrapper.find("[data-edit-size]").on("click", event => open_editor(event.currentTarget.dataset.editSize));
}


function measure_single_chart_size(chart, sizes) {
	const { call, open_report } = frappe.garment_measurement;
	const options = sizes.map(size => size.size_code);
	const dialog = new frappe.ui.Dialog({
		title: __("Single-Size Measurement"),
		fields: [
			{ fieldtype: "Select", fieldname: "size_code", label: __("Size"), options, default: options[0], reqd: 1 },
			{ fieldtype: "Int", fieldname: "sample_count", label: __("Sample Count"), default: 12, reqd: 1 },
			{ fieldtype: "Check", fieldname: "key_points_only", label: __("Key Measurements Only"), default: 1 },
		],
	});
	dialog.$wrapper.one("hidden.bs.modal", () => dialog.$wrapper.remove());
	dialog.set_primary_action(__("Start Measurement"), async values => {
		const button = dialog.get_primary_btn();
		button.prop("disabled", true);
		try {
			const report = await call("start_report", {
				order_name: chart.reference_order,
				size_chart: chart.name,
				...values,
			});
			if (!dialog.display) return;
			dialog.$wrapper.one("hidden.bs.modal", () => open_report(report));
			dialog.hide();
		} finally {
			button.prop("disabled", false);
		}
	});
	dialog.show();
}

async function measure_all_chart_sizes(chart, button) {
	const { call, open_report } = frappe.garment_measurement;
	const order_name = chart.reference_order;
	button.disabled = true;
	try {
		const plan = await call("get_all_size_plan", { order_name });
		if (plan.some(size => size.size_chart !== chart.name)) {
			frappe.msgprint(__("The size chart does not belong to this customer and style."));
			return;
		}
		const report = await call("start_all_sizes", {
			order_name, batch_id: crypto.randomUUID(), expected_plan: plan,
		});
		if (button.isConnected) open_report(report);
	} finally {
		button.disabled = false;
	}
}
