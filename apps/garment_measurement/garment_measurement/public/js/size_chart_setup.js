(function () {
	"use strict";

	const api = (method, args) => frappe.xcall("garment_measurement.size_chart_setup." + method, args);
	const esc = value => frappe.utils.escape_html(String(value ?? ""));

	class SizeChartSetup {
		constructor(order, on_saved, template_name, edit_size) {
			this.edit_size = edit_size;
			this.reference_order = order;
			this.template_name = template_name;
			this.on_saved = on_saved;
			this.points = [];
			this.entries = new Map();
			this.context = null;
			this.phase = template_name ? "sizes" : "points";
			this.saving = false;
			this.dialog = new frappe.ui.Dialog({
				title: edit_size ? __("Edit Size {0}", [edit_size]) : __("Add Size Chart"),
				size: "large",
				fields: [
					{ fieldtype: "Link", fieldname: "reference_order", label: __("Reference Production Order"),
						options: "Production Order", reqd: 1, onchange: () => this.load_order() },
					{ fieldtype: "Link", fieldname: "size_run", label: __("Size Run"),
						options: "Accessory Size Run", reqd: 1, get_query: () => ({ filters: { is_active: 1 } }) },
					{ fieldtype: "Select", fieldname: "measurement_unit", label: __("Measurement Unit"),
						options: ["cm", "mm", "in"], default: "cm", reqd: 1 },
					{ fieldtype: "HTML", fieldname: "editor" },
				],
			});
			this.body = this.dialog.fields_dict.editor.$wrapper;
			this.dialog.$wrapper.one("hidden.bs.modal", () => {
				this.closed = true;
				this.dialog.$wrapper.remove();
			});
			this.bind();
			this.set_phase(this.phase);
			this.dialog.show();
			if (order) this.dialog.set_value("reference_order", order);
		}

		async load_order() {
			const order_name = this.dialog.get_value("reference_order");
			if (order_name === this.loading_order) return;
			this.loading_order = order_name;
			this.context = null;
			this.points = [];
			this.entries.clear();
			this.active_size = null;
			this.draw();
			if (!order_name) return;
			try {
				const context = await api("get_setup", {
					order_name,
					template_name: order_name === this.reference_order ? this.template_name : undefined,
					edit_size: this.edit_size,
				});
				if (this.closed || this.loading_order !== order_name) return;
				await this.dialog.set_value("size_run", context.size_run || "");
				await this.dialog.set_value("measurement_unit", context.unit || "cm");
				if (this.closed || this.loading_order !== order_name) return;
				this.context = context;
				this.points = context.points?.length ? context.points : [{ name: "", key: 1 }];
				if (this.template_name) {
					this.sizes = context.sizes;
					this.existing_sizes = new Set(context.existing_sizes.map(size => size.toLowerCase()));
					this.completed_sizes = new Set((context.completed_sizes || []).map(size => size.toLowerCase()));
					if (context.edited_size) {
						this.active_size = this.edit_size;
						this.existing_sizes.delete(this.edit_size.toLowerCase());
						this.entries.set(this.edit_size, context.edit_values.map(point => {
							const [minus, plus] = point.tolerance ?? ["", ""];
							return { target: String(point.target ?? ""), minus: String(minus), plus: String(plus), split: minus !== plus };
						}));
					}
				}
				this.draw();
				this.update_primary();
			} catch {
				if (this.loading_order === order_name) this.loading_order = null;
			}
		}

		bind() {
			// Retain values as users switch sizes or return to the point list.
			this.body.on("input", "[data-point-name]", event => {
				this.points[Number(event.target.dataset.pointName)].name = event.target.value;
			});
			this.body.on("change", "[data-point-key]", event => {
				this.points[Number(event.target.dataset.pointKey)].key = Number(event.target.checked);
			});
			this.body.on("click", "[data-add-point]", () => {
				this.points.push({ name: "", key: 1 });
				this.entries.forEach(values => values.push({ target: "", minus: "", plus: "", split: false }));
				this.draw();
				this.body.find("[data-point-name]").last().trigger("focus");
			});
			this.body.on("click", "[data-remove-last]", () => {
				this.points.pop();
				this.entries.forEach(values => values.pop());
				this.draw();
			});
			this.body.on("change", "[data-size]", event => this.select_size(event.target.value));
			this.body.on("click", "[data-remove-size]", () => {
				this.entries.delete(this.active_size);
				this.active_size = this.entries.keys().next().value ?? "";
				this.draw();
			});
			this.body.on("click", "[data-back]", () => this.set_phase("points"));
			this.body.on("input", "[data-value]", event => {
				const { row, value } = event.target.dataset;
				this.entries.get(this.active_size)[Number(row)][value] = event.target.value;
				this.update_size_option();
			});
			this.body.on("change", "[data-split]", event => {
				const entry = this.entries.get(this.active_size)[Number(event.target.dataset.split)];
				entry.split = event.target.checked;
				if (entry.split) entry.plus = entry.minus;
				this.draw();
				this.body.find(`[data-split="${event.target.dataset.split}"]`).trigger("focus");
			});
		}

		select_size(size) {
			if (this.saving) return;
			this.active_size = size;
			if (size && !this.entries.has(size)) {
				this.entries.set(size, this.points.map(() => ({ target: "", minus: "", plus: "", split: false })));
			}
			this.draw();
			this.update_primary();
			this.body.find("[data-value=target]").first().trigger("focus");
		}

		size_added(size) {
			if (this.template_name) return this.completed_sizes.has(size.toLowerCase());
			const values = this.entries.get(size);
			return values?.length && values.every(row => /^\+?(?:\d+(?:[.,]\d{0,4})?|[.,]\d{1,4})$/.test(row.target.trim())
				&& Number(row.target.trim().replace(",", ".")) < 1000000);
		}

		size_label(size) {
			if (this.size_added(size)) return `${size} · ${__("Added")}`;
			if (this.existing_sizes?.has(size.toLowerCase())) return `${size} · ${__("Existing Size Chart")}`;
			return size;
		}

		update_size_option() {
			const option = this.body.find("[data-size] option:selected")[0];
			if (option?.value) option.textContent = this.size_label(option.value);
		}

		next_unrecorded_size() {
			const index = this.sizes.indexOf(this.active_size) + 1;
			return [...this.sizes.slice(index), ...this.sizes.slice(0, index)]
				.find(size => !this.existing_sizes.has(size.toLowerCase()));
		}

		async next() {
			const values = this.dialog.get_values();
			const context = this.context;
			if (!values || !context) return;
			const names = this.points.map(point => point.name.trim().toLowerCase());
			if (!names.length || names.some(name => !name) || new Set(names).size !== names.length) {
				frappe.msgprint(__("Enter a different name for each measurement point."));
				return;
			}
			const button = this.dialog.get_primary_btn();
			button.prop("disabled", true);
			try {
				const sizes = await frappe.xcall("garment_measurement.api.get_size_options", { size_run: values.size_run });
				if (this.closed || context !== this.context || values.reference_order !== this.dialog.get_value("reference_order")
					|| values.size_run !== this.dialog.get_value("size_run")) return;
				const existing = new Set(context.existing_sizes.map(size => size.toLowerCase()));
				this.sizes = sizes.filter(size => !existing.has(size.toLowerCase()));
				if (!this.sizes.length) {
					frappe.msgprint(__("This run has no sizes without a size chart."));
					return;
				}
				for (const size of this.entries.keys()) {
					if (!this.sizes.includes(size)) this.entries.delete(size);
				}
				if (!this.entries.has(this.active_size)) this.active_size = this.entries.keys().next().value ?? "";
				this.set_phase("sizes");
			} finally {
				button.prop("disabled", false);
			}
		}

		set_phase(phase) {
			this.phase = phase;
			const entering_sizes = phase === "sizes";
			for (const field of ["reference_order", "size_run", "measurement_unit"]) {
				this.dialog.fields_dict[field].$wrapper.toggle(!entering_sizes);
			}
			this.draw();
			this.update_primary();
		}

		update_primary() {
			if (this.phase === "points") {
				this.dialog.set_primary_action(__("Next: Sizes"), () => this.next());
				return;
			}
			if (!this.template_name) {
				this.dialog.set_primary_action(__("Save Size Charts"), () => this.save());
				return;
			}
			if (!this.sizes) {
				this.dialog.get_primary_btn().addClass("hide");
				return;
			}
			const next = this.next_unrecorded_size();
			if (this.existing_sizes.has(this.active_size?.toLowerCase()) || !next) {
				this.dialog.set_primary_action(
					next ? __("Enter Next Size: {0}", [next]) : __("Done"),
					() => next ? this.select_size(next) : this.dialog.hide(),
				);
			} else {
				this.dialog.set_primary_action(__("Save Size"), () => this.save());
				this.dialog.get_primary_btn().prop("disabled", !this.active_size);
			}
		}

		draw() {
			if (!this.context) {
				this.body.empty();
				return;
			}
			const css = `<style>
				.gm-chart-setup .gm-chart-row { border-top: 1px solid var(--border-color); padding: 8px 0; }
				.gm-chart-setup .gm-point-row { display: grid; grid-template-columns: 2em minmax(0, 1fr) auto; align-items: center; gap: 8px; }
				.gm-chart-setup .gm-chart-values { display: grid; grid-template-columns: repeat(auto-fit, minmax(75px, 1fr)); gap: 8px; }
				.gm-chart-setup .gm-chart-values label { min-width: 0; margin: 0; }
				.gm-chart-setup input.form-control { font-size: 16px; min-width: 0; }
				.gm-chart-setup .gm-chart-point { display: block; overflow-wrap: anywhere; margin-bottom: 4px; }
				.gm-chart-setup .gm-chart-tools { display: flex; flex-wrap: wrap; gap: 6px; margin-block: 8px; }
			</style>`;
			this.body.html(`${css}<section class="gm-chart-setup">${this.phase === "points" ? this.point_rows() : this.size_rows()}</section>`);
		}

		point_rows() {
			const locked = this.context.existing_sizes.length > 0;
			const rows = this.points.map((point, index) => `
				<div class="gm-chart-row gm-point-row">
					<strong>${index + 1}</strong>
					<input type="text" class="form-control" data-point-name="${index}" value="${esc(point.name)}" ${locked ? "readonly" : ""}
						aria-label="${esc(__("Measurement Point") + " " + (index + 1))}">
					<label class="mb-0"><input type="checkbox" data-point-key="${index}" ${point.key ? "checked" : ""} ${locked ? "disabled" : ""}> ${esc(__("Key Measurement"))}</label>
				</div>`).join("");
			return `<h5>${esc(__("Numbered Measurement Points"))}</h5>
				${this.context.template_size ? `<p class="text-muted">${esc(__("Points copied from size {0}.", [this.context.template_size]))}</p>` : ""}
				${rows}
				${locked ? "" : `<div class="gm-chart-tools">
					<button type="button" class="btn btn-default" data-add-point>${esc(__("Add Measurement Point"))}</button>
					${this.points.length > 1 ? `<button type="button" class="btn btn-default" data-remove-last>${esc(__("Remove Last Point"))}</button>` : ""}
				</div>`}`;
		}

		size_rows() {
			const values = this.entries.get(this.active_size);
			const locked = this.existing_sizes?.has(this.active_size?.toLowerCase());
			const options = this.sizes.map(size => `<option value="${esc(size)}" ${size === this.active_size ? "selected" : ""}
				${this.existing_sizes?.has(size.toLowerCase()) ? "disabled" : ""}>${esc(this.size_label(size))}</option>`).join("");
			const field = (value, name, index, label) => `
				<label><small>${esc(__(label))}</small><input class="form-control" type="text" inputmode="decimal"
					data-value="${name}" data-row="${index}" value="${esc(value)}" ${locked ? "disabled" : ""}></label>`;
			const rows = values?.map((entry, index) => `
				<div class="gm-chart-row">
					<strong class="gm-chart-point">${index + 1}. ${esc(this.points[index].name.trim())}</strong>
					<div class="gm-chart-values">
						${field(entry.target, "target", index, "Standard Value")}
						${field(entry.minus, "minus", index, entry.split ? "Lower Tolerance" : "Tolerance ±")}
						${entry.split ? field(entry.plus, "plus", index, "Upper Tolerance") : ""}
					</div>
					<label class="small mt-1 mb-0"><input type="checkbox" data-split="${index}" ${entry.split ? "checked" : ""} ${locked ? "disabled" : ""}>
						${esc(__("Enter lower and upper tolerances separately"))}</label>
				</div>`).join("") ?? "";
			return `<h5>${esc(__("Sizes"))} · ${esc(this.context.style)} · ${esc(this.dialog.get_value("measurement_unit"))}</h5>
				<label class="d-block">${esc(__("Size"))}
					<select class="form-control" data-size ${this.edit_size ? "disabled" : ""}><option value="">${esc(__("Choose a Size"))}</option>${options}</select>
				</label>
				${this.template_name ? (!this.next_unrecorded_size() ? `<p class="text-muted">${esc(__("This run has no sizes without a size chart."))}</p>` : "") : `
					<div class="gm-chart-tools">
						<button type="button" class="btn btn-default" data-back>${esc(__("Back to Measurement Points"))}</button>
						${values ? `<button type="button" class="btn btn-default" data-remove-size>${esc(__("Remove This Size"))}</button>` : ""}
					</div>`}
				${rows}`;
		}

		async save() {
			if (this.saving) return;
			const selected = this.template_name ? [this.active_size] : [...this.entries.keys()];
			if (!selected.length || !selected[0]) {
				frappe.msgprint(__("Choose a Size"));
				return;
			}
			const args = {
				order_name: this.dialog.get_value("reference_order"),
				size_run: this.dialog.get_value("size_run"),
				unit: this.dialog.get_value("measurement_unit"),
				points: this.points,
				template_name: this.template_name,
				original_size: this.context.edited_size,
				sizes: selected.map(code => ({
					code,
					values: this.entries.get(code).map(({ target, minus, plus, split }) => ({ target, minus, plus: split ? plus : minus })),
				})),
			};
			const button = this.dialog.get_primary_btn();
			this.saving = true;
			button.prop("disabled", true);
			const controls = this.body.find("input:enabled, select:enabled");
			controls.prop("disabled", true);
			try {
				const saved = await api("add_size_charts", args);
				if (this.template_name && !this.edit_size) {
					const code = selected[0].toLowerCase();
					this.existing_sizes.add(code);
					this.completed_sizes.add(code);
					if (!this.closed) {
						this.draw();
						this.update_primary();
					}
				} else {
					this.dialog.hide();
				}
				frappe.show_alert({ message: __("Saved {0} sizes in the style chart.", [saved.size_count]), indicator: "green" });
				this.on_saved?.(saved.name);
			} finally {
				controls.prop("disabled", false);
				button.prop("disabled", false);
				this.saving = false;
			}
		}
	}

	frappe.garment_size_chart_setup = (order, on_saved, template_name, edit_size) =>
		new SizeChartSetup(order, on_saved, template_name, edit_size);
	frappe.listview_settings["Garment Size Chart"] = {
		onload(listview) {
			const get_filters = listview.get_filters_for_args.bind(listview);
			listview.get_filters_for_args = () => [...get_filters(), [listview.doctype, "is_matrix", "=", 1]];
			listview.make_new_doc = () => frappe.garment_size_chart_setup(null, name => {
				frappe.set_route("Form", "Garment Size Chart", name);
			});
		},
	};
})();
