(function () {
	"use strict";

	const API = "garment_measurement.breakdown.";
	const STYLE_ID = "gm-breakdown-style";

	function ensure_style() {
		if (document.getElementById(STYLE_ID)) return;
		const css = `
.gm-bd { margin: 8px 0 16px; }
.gm-bd-head { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 8px; }
.gm-bd-title { font-weight: 600; font-size: 14px; margin-right: auto; }
.gm-bd-sub { color: var(--text-muted); font-weight: 400; font-size: 12px; margin-left: 6px; }
.gm-bd-warn { background: var(--alert-bg-warning, #fff5e6); color: var(--alert-text-warning, #7c4a03);
	border-radius: 6px; padding: 6px 10px; margin-bottom: 8px; font-size: 12px; }
.gm-bd-warn div + div { margin-top: 2px; }
.gm-bd-tabs { display: inline-flex; border: 1px solid var(--border-color, #d1d8dd); border-radius: 6px; overflow: hidden; margin-bottom: 8px; }
.gm-bd-tabs button { border: 0; background: var(--card-bg, #fff); padding: 4px 12px; font-size: 12px; color: var(--text-muted); }
.gm-bd-tabs button.active { background: var(--gray-900, #1f272e); color: #fff; font-weight: 600; }
.gm-bd-scroll { overflow-x: auto; -webkit-overflow-scrolling: touch; border: 1px solid var(--border-color, #d1d8dd); border-radius: 6px; }
.gm-bd table { border-collapse: separate; border-spacing: 0; width: 100%; font-size: 13px; font-variant-numeric: tabular-nums; }
.gm-bd th, .gm-bd td { border-right: 1px solid var(--border-color, #d1d8dd); border-bottom: 1px solid var(--border-color, #d1d8dd);
	padding: 4px 8px; white-space: nowrap; text-align: center; background: var(--card-bg, #fff); }
.gm-bd tr > :last-child { border-right: 0; }
.gm-bd thead th { background: var(--gm-bd-head, #dce9f5); font-weight: 700; }
.gm-bd tfoot td { background: var(--gm-bd-foot, #fdf0c8); font-weight: 700; border-bottom: 0; }
.gm-bd td.gm-bd-po, .gm-bd td.gm-bd-color { text-align: left; }
.gm-bd .gm-bd-sum { font-weight: 700; }
.gm-bd .gm-bd-sticky { position: sticky; left: 0; z-index: 1; }
.gm-bd td.gm-bd-extra { background: var(--gm-bd-extra, #e3f4e8); }
.gm-bd .gm-bd-plus { display: block; font-size: 10px; line-height: 1; color: var(--green-600, #2f8f4e); }
.gm-bd-empty { color: var(--text-muted); font-size: 13px; padding: 10px 0; }
.gm-bd-meta { color: var(--text-muted); font-size: 12px; margin-top: 6px; }
.gm-bd-edit td { padding: 2px; }
.gm-bd-edit input { width: 100%; min-width: 48px; border: 1px solid transparent; background: transparent; text-align: center;
	padding: 4px 2px; border-radius: 4px; font-variant-numeric: tabular-nums; }
.gm-bd-edit input:focus { border-color: var(--primary, #2490ef); background: var(--control-bg, #f4f5f6); outline: none; }
.gm-bd-edit td.gm-bd-po input, .gm-bd-edit td.gm-bd-color input { text-align: left; min-width: 96px; }
.gm-bd-edit input.gm-bd-adjusted { color: var(--green-700, #23733d); font-weight: 700; }
.gm-bd-del { border: 0; background: none; color: var(--text-muted); padding: 0 6px; font-size: 16px; }
.gm-bd-tools { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin: 8px 0; font-size: 12px; }
.gm-bd-tools input { width: 64px; }
[data-theme="dark"] .gm-bd { --gm-bd-head: #1f3347; --gm-bd-foot: #3d3418; --gm-bd-extra: #1d3a27; }
@media (max-width: 767px) {
	.gm-bd table { font-size: 12px; }
	.gm-bd th, .gm-bd td { padding: 4px 6px; }
	.gm-bd-edit input { min-width: 40px; }
	.gm-bd-edit td.gm-bd-po input, .gm-bd-edit td.gm-bd-color input { min-width: 84px; }
}`;
		const style = document.createElement("style");
		style.id = STYLE_ID;
		style.textContent = css;
		document.head.appendChild(style);
	}

	const esc = (value) => frappe.utils.escape_html(value == null ? "" : String(value));
	const num = (value) => (value ? format_number(value, null, 0) : "");
	const int = (value) => {
		const n = parseInt(String(value == null ? "" : value).replace(/[,，\s]/g, ""), 10);
		return Number.isFinite(n) && n > 0 ? n : 0;
	};

	// mode: "customer" shows 客人订单数, "production" shows 实际生产数 with extra highlighted.
	function matrix_html(data, mode) {
		const sizes = data.sizes || [];
		const lines = data.lines || [];
		if (!lines.length) return `<div class="gm-bd-empty">${__("No PO, color and size quantities yet.")}</div>`;
		const production = mode === "production";
		const has_po = lines.some((line) => line.po_no);
		const head = (has_po ? `<th class="gm-bd-sticky">${__("PO No")}</th>` : "")
			+ `<th${has_po ? "" : ' class="gm-bd-sticky"'}>${__("Color")}</th>`
			+ sizes.map((size) => `<th>${esc(size)}</th>`).join("")
			+ `<th>${__("Total")}</th>`;
		const cell = (line, size) => {
			const ordered = line.quantities[size] || 0;
			if (!production) return `<td>${num(ordered)}</td>`;
			const made = line.production[size] || 0;
			const diff = made - ordered;
			if (!diff) return `<td>${num(made)}</td>`;
			return `<td class="gm-bd-extra" title="${esc(__("Customer {0}", [ordered]))}">${num(made) || 0}`
				+ `<span class="gm-bd-plus">${diff > 0 ? "+" : ""}${diff}</span></td>`;
		};
		const body = lines.map((line) => "<tr>"
			+ (has_po ? `<td class="gm-bd-po gm-bd-sticky">${esc(line.po_no)}</td>` : "")
			+ `<td class="gm-bd-color${has_po ? "" : " gm-bd-sticky"}">${esc(line.color_name)}</td>`
			+ sizes.map((size) => cell(line, size)).join("")
			+ `<td class="gm-bd-sum">${num(production ? line.production_total : line.total)}</td></tr>`).join("");
		const totals = production ? data.production_size_totals : data.size_totals;
		const foot = `<td class="gm-bd-sticky" colspan="${has_po ? 2 : 1}" style="text-align:left">${__("Grand Total")} TOTAL</td>`
			+ sizes.map((size) => `<td>${num(totals[size])}</td>`).join("")
			+ `<td>${num(production ? data.production_total : data.total)}</td>`;
		return `<div class="gm-bd-scroll"><table><thead><tr>${head}</tr></thead><tbody>${body}</tbody>`
			+ `<tfoot><tr>${foot}</tr></tfoot></table></div>`;
	}

	function warnings_html(data) {
		const items = data.warnings || [];
		if (!items.length) return "";
		return `<div class="gm-bd-warn">${items.map((w) => `<div>⚠ ${esc(w)}</div>`).join("")}</div>`;
	}

	// Manual total: show the typed quantity and the spare pieces (customer sum hidden).
	// Automatic total: the order quantity is the customer breakdown sum.
	function quantity_text(data) {
		if (data.manual_qty === false) {
			return __("Total quantity = customer breakdown total {0} (automatic).", [num(data.total) || 0]);
		}
		const spare = (data.order_quantity || 0) - (data.total || 0);
		const spare_text = spare >= 0 ? num(spare) || 0 : `<span class="text-danger">${spare}</span>`;
		return __("Total quantity {0} (typed), spare pieces {1}.", [num(data.order_quantity) || 0, spare_text]);
	}

	function meta_html(data) {
		if (!(data.lines || []).length) return "";
		const extra = (data.production_total || 0) - (data.total || 0);
		const pct = data.total ? ((extra * 100) / data.total).toFixed(1) : "0";
		return `<div class="gm-bd-meta">${quantity_text(data)} `
			+ `${__("Production quantity {0} (extra {1}, {2}%).", [num(data.production_total) || 0, (extra > 0 ? "+" : "") + extra, pct])}</div>`;
	}

	function tabs_html(mode) {
		return `<div class="gm-bd-tabs">`
			+ `<button type="button" data-mode="customer" class="${mode === "customer" ? "active" : ""}">${__("Customer Quantity")}</button>`
			+ `<button type="button" data-mode="production" class="${mode === "production" ? "active" : ""}">${__("Production Quantity")}</button>`
			+ `</div>`;
	}

	function totals_of(state) {
		const data = { sizes: state.sizes, lines: [], size_totals: {}, production_size_totals: {}, total: 0, production_total: 0,
			order_quantity: state.order_quantity, manual_qty: state.manual_qty };
		state.sizes.forEach((s) => { data.size_totals[s] = 0; data.production_size_totals[s] = 0; });
		state.lines.forEach((line) => {
			let total = 0;
			let made_total = 0;
			state.sizes.forEach((s) => {
				const q = int(line.quantities[s]);
				const m = made_of(line, s);
				total += q;
				made_total += m;
				data.size_totals[s] += q;
				data.production_size_totals[s] += m;
			});
			line.total = total;
			line.production_total = made_total;
			data.total += total;
			data.production_total += made_total;
			if (total || made_total || line.color_name || line.po_no) data.lines.push(line);
		});
		return data;
	}

	function made_of(line, size) {
		const v = line.production[size];
		return v === undefined || v === null || v === "" ? int(line.quantities[size]) : int(v);
	}

	function open_editor(order_name, initial, on_done) {
		const state = {
			mode: "customer",
			size_run: initial.size_run || "",
			sizes: initial.size_run ? (initial.sizes || []).slice() : [],
			order_quantity: initial.order_quantity || 0,
			manual_qty: initial.manual_qty,
			lines: (initial.lines || []).map((l) => ({
				po_no: l.po_no || "", color_name: l.color_name || "",
				quantities: Object.assign({}, l.quantities), production: Object.assign({}, l.production),
			})),
			warnings: [],
		};
		if (!state.lines.length) state.lines.push({ po_no: "", color_name: "", quantities: {}, production: {} });

		const dialog = new frappe.ui.Dialog({
			title: __("Edit PO, Color and Size Breakdown"),
			size: "extra-large",
			fields: [
				{
					fieldtype: "Link", fieldname: "size_run", label: __("Size Run"), options: "Production Size Run", reqd: 1,
					default: state.size_run,
					get_query: () => ({ filters: { is_active: 1 } }),
					description: __("Pick the size run first; its sizes become the columns. No suitable run? Type a name and choose Create."),
					onchange: () => change_run(dialog.get_value("size_run")),
				},
				{ fieldtype: "Section Break", label: __("Paste customer breakdown from Excel"), collapsible: 1, collapsible_depends_on: "eval:0" },
				{
					fieldtype: "HTML", fieldname: "paste_help",
					options: `<div class="text-muted small">${__("Copy the customer's table including the header row (PO No, Color, sizes, Total) and paste it below, or upload an .xlsx/.csv file, then click Read. The size run is picked automatically if none is selected. Total columns and the TOTAL row are only used for checking. Production quantities you adjusted are kept.")}</div>`,
				},
				{ fieldtype: "Small Text", fieldname: "text", label: __("Paste from Excel") },
				{ fieldtype: "Attach", fieldname: "file_url", label: __("Or upload Excel/CSV") },
				{ fieldtype: "Button", fieldname: "read_sheet", label: __("Read") },
				{ fieldtype: "Section Break" },
				{ fieldtype: "HTML", fieldname: "grid" },
			],
			primary_action_label: __("Save"),
			primary_action: async () => {
				if (!state.size_run) {
					frappe.msgprint(__("Select a size run first."));
					return;
				}
				const lines = state.lines.map((l) => {
					const production = {};
					state.sizes.forEach((s) => { production[s] = made_of(l, s); });
					return { po_no: l.po_no, color_name: l.color_name, quantities: l.quantities, production };
				});
				const data = await frappe.xcall(API + "save_breakdown", {
					production_order_name: order_name, size_run: state.size_run, lines: JSON.stringify(lines),
				});
				dialog.hide();
				frappe.show_alert({ message: __("Breakdown saved."), indicator: data.difference ? "orange" : "green" });
				on_done(data);
			},
		});

		async function change_run(run) {
			if (!run || run === state.size_run) return;
			const sizes = await frappe.xcall(API + "get_run_sizes", { size_run: run });
			const keep = new Set(sizes.map((s) => s.toLowerCase()));
			const lost = state.sizes.filter((s) => !keep.has(s.toLowerCase())
				&& state.lines.some((l) => int(l.quantities[s]) || int(l.production[s])));
			const apply = () => {
				state.size_run = run;
				state.sizes = sizes;
				draw();
			};
			if (!lost.length) return apply();
			frappe.confirm(
				__("Sizes {0} are not in this run and their quantities will be dropped. Continue?", [lost.join(" / ")]),
				apply,
				() => dialog.set_value("size_run", state.size_run)
			);
		}

		dialog.fields_dict.read_sheet.$input.on("click", async () => {
			const values = dialog.get_values(true);
			if (!values.file_url && !(values.text || "").trim()) {
				frappe.msgprint(__("Paste the table or upload a file first."));
				return;
			}
			const data = await frappe.xcall(API + "parse_customer_sheet", {
				production_order_name: order_name, text: values.file_url ? null : values.text,
				file_url: values.file_url || null, size_run: state.size_run || null,
			});
			state.size_run = data.size_run;
			state.sizes = data.sizes;
			state.lines = data.lines.map((l) => ({ po_no: l.po_no, color_name: l.color_name,
				quantities: Object.assign({}, l.quantities), production: Object.assign({}, l.production) }));
			state.warnings = (data.warnings || []).filter((w) => !/^手填总数量|^The typed total/.test(w));
			state.mode = "customer";
			dialog.set_value("size_run", data.size_run);
			draw();
			frappe.show_alert({ message: __("Read {0} rows. Check, adjust production quantities if needed, then Save.", [data.lines.length]), indicator: "blue" });
		});

		function grid_html() {
			if (!state.size_run) return `<div class="gm-bd-empty">${__("Pick a size run or paste the customer's table to start.")}</div>`;
			const production = state.mode === "production";
			const head = `<th>${__("PO No")}</th><th>${__("Color")}</th>`
				+ state.sizes.map((s) => `<th>${esc(s)}</th>`).join("") + `<th>${__("Total")}</th><th></th>`;
			const body = state.lines.map((l, i) => `<tr data-i="${i}">`
				+ `<td class="gm-bd-po"><input data-f="po_no" value="${esc(l.po_no)}" ${production ? "disabled" : ""}></td>`
				+ `<td class="gm-bd-color"><input data-f="color_name" value="${esc(l.color_name)}" ${production ? "disabled" : ""}></td>`
				+ state.sizes.map((s) => {
					const q = int(l.quantities[s]);
					const value = production ? made_of(l, s) : q;
					const adjusted = production && value !== q;
					return `<td><input inputmode="numeric" data-s="${esc(s)}" value="${value || ""}" class="${adjusted ? "gm-bd-adjusted" : ""}"`
						+ `${adjusted ? ` title="${esc(__("Customer {0}", [q]))}"` : ""}></td>`;
				}).join("")
				+ `<td class="gm-bd-sum" data-total="${i}"></td>`
				+ `<td>${production ? "" : `<button type="button" class="gm-bd-del" data-del="${i}" title="${__("Delete row")}">×</button>`}</td></tr>`).join("");
			const foot = `<td colspan="2" style="text-align:left">${__("Grand Total")} TOTAL</td>`
				+ state.sizes.map((s) => `<td data-col="${esc(s)}"></td>`).join("") + `<td data-grand></td><td></td>`;
			const tools = production
				? `<div class="gm-bd-tools">${__("Extra for seconds")}: <input type="number" min="0" step="0.5" class="form-control input-xs" data-pct value="3"> %`
					+ ` <button type="button" class="btn btn-xs btn-default" data-apply-pct>${__("Apply to all cells (round up)")}</button>`
					+ ` <button type="button" class="btn btn-xs btn-default" data-reset>${__("Reset to customer quantity")}</button>`
					+ `<span class="text-muted">${__("Or type the production quantity in any cell.")}</span></div>`
				: `<div class="gm-bd-tools"><button type="button" class="btn btn-xs btn-default" data-add>${__("+ Add row")}</button></div>`;
			return `<div class="gm-bd">${tabs_html(state.mode)}${state.warnings.length ? warnings_html({ warnings: state.warnings }) : ""}`
				+ `<div class="gm-bd-scroll"><table class="gm-bd-edit"><thead><tr>${head}</tr></thead><tbody>${body}</tbody>`
				+ `<tfoot><tr>${foot}</tr></tfoot></table></div>${tools}<div class="gm-bd-summary"></div></div>`;
		}

		function update_totals() {
			const data = totals_of(state);
			const $w = dialog.fields_dict.grid.$wrapper;
			const production = state.mode === "production";
			state.lines.forEach((l, i) => $w.find(`[data-total="${i}"]`).text(num(production ? l.production_total : l.total)));
			state.sizes.forEach((s) => $w.find(`[data-col="${CSS.escape(s)}"]`).text(num((production ? data.production_size_totals : data.size_totals)[s])));
			$w.find("[data-grand]").text(num(production ? data.production_total : data.total));
			const warnings = [];
			if (state.manual_qty !== false && data.total > state.order_quantity) {
				warnings.push(__("The typed total quantity {0} is {1} less than the customer breakdown total {2}.",
					[state.order_quantity, data.total - state.order_quantity, data.total]));
			}
			$w.find(".gm-bd-summary").html(warnings_html({ warnings }) + meta_html(Object.assign(data, { lines: data.lines.length ? data.lines : [{}] })));
		}

		function draw() {
			const $w = dialog.fields_dict.grid.$wrapper;
			$w.html(grid_html());
			update_totals();
		}

		const $grid = dialog.fields_dict.grid.$wrapper;
		$grid.on("input", "input[data-s]", function () {
			const i = +$(this).closest("tr").data("i");
			const size = $(this).data("s") + "";
			const line = state.lines[i];
			if (state.mode === "customer") {
				const before = made_of(line, size);
				const old = int(line.quantities[size]);
				line.quantities[size] = int(this.value);
				// A cell nobody adjusted keeps production = customer quantity.
				if (before === old) delete line.production[size];
			} else {
				line.production[size] = int(this.value);
				$(this).toggleClass("gm-bd-adjusted", int(this.value) !== int(line.quantities[size]));
			}
			update_totals();
		});
		$grid.on("input", "input[data-f]", function () {
			state.lines[+$(this).closest("tr").data("i")][$(this).data("f")] = this.value;
		});
		$grid.on("click", "[data-mode]", function () { state.mode = $(this).data("mode"); draw(); });
		$grid.on("click", "[data-add]", () => {
			const last = state.lines[state.lines.length - 1] || {};
			state.lines.push({ po_no: "", color_name: last.color_name || "", quantities: {}, production: {} });
			draw();
			$grid.find(`tr[data-i="${state.lines.length - 1}"] input[data-f="po_no"]`).focus();
		});
		$grid.on("click", "[data-del]", function () { state.lines.splice(+$(this).data("del"), 1); draw(); });
		$grid.on("click", "[data-apply-pct]", () => {
			const pct = parseFloat($grid.find("[data-pct]").val()) || 0;
			state.lines.forEach((l) => state.sizes.forEach((s) => {
				const q = int(l.quantities[s]);
				if (q) l.production[s] = Math.ceil(q * (1 + pct / 100) - 1e-9);
			}));
			draw();
		});
		$grid.on("click", "[data-reset]", () => { state.lines.forEach((l) => { l.production = {}; }); draw(); });
		$grid.on("keydown", "input", function (e) {
			if (e.key !== "Enter") return;
			e.preventDefault();
			const inputs = $grid.find("input:not([disabled]):not([data-pct])");
			inputs.eq(inputs.index(this) + 1).focus().select();
		});

		draw();
		dialog.show();
		return dialog;
	}

	async function render_order_breakdown(frm) {
		ensure_style();
		frm.$gm_breakdown && frm.$gm_breakdown.remove();
		if (frm.is_new()) return;
		const $box = $('<div class="gm-bd form-section"></div>');
		frm.$gm_breakdown = $box;
		const anchor = frm.fields_dict.size_detail || frm.fields_dict.qty;
		if (anchor && anchor.wrapper) {
			$(anchor.wrapper).closest(".form-section, .section-body").first().before($box);
		} else {
			$(frm.layout.wrapper).prepend($box);
		}
		const name = frm.doc.name;
		let data;
		try {
			data = await frappe.xcall(API + "get_breakdown", { production_order_name: name });
		} catch (e) {
			$box.remove();
			return;
		}
		if (frm.doc.name !== name || frm.$gm_breakdown !== $box) return;
		let mode = "customer";
		const draw = (d) => {
			data = d;
			const run = d.size_run ? `<span class="gm-bd-sub">${__("Size Run")}: ${esc(d.size_run)}</span>` : "";
			$box.html(`<div class="gm-bd-head"><div class="gm-bd-title">${__("Customer PO / Color / Size Breakdown")}${run}</div></div>`
				+ ((d.lines || []).length ? tabs_html(mode) : "")
				+ warnings_html(d) + matrix_html(d, mode) + meta_html(d));
			$box.find("[data-mode]").on("click", function () { mode = $(this).data("mode"); draw(data); });
			if (!d.can_edit) return;
			$(`<button class="btn btn-xs btn-default">${(d.lines || []).length ? __("Edit Breakdown") : __("Add Breakdown")}</button>`)
				.on("click", () => open_editor(name, data, () => frm.reload_doc())).appendTo($box.find(".gm-bd-head"));
		};
		frm.$gm_breakdown_data = data;
		draw(data);
		apply_quantity_mode(frm);
	}

	// 手动填写数量: checked → 总数量 is typed and the difference is 备用件数;
	// unchecked → 总数量 is read-only and equals the customer breakdown total.
	function apply_quantity_mode(frm) {
		if (!frm.fields_dict.manual_qty || !frm.fields_dict.qty) return;
		const data = frm.$gm_breakdown_data;
		const has_rows = !!(data && (data.lines || []).length);
		const manual = !!frm.doc.manual_qty;
		frm.set_df_property("qty", "read_only", manual || !has_rows ? 0 : 1);
		let description = "";
		if (!manual && has_rows) description = __("Automatic: customer breakdown total.");
		else if (!manual) description = __("No breakdown yet; type the quantity until one is added.");
		frm.set_df_property("qty", "description", description);
		if (!has_rows) return;
		if (!manual && frm.doc.qty !== data.total) {
			frm.set_value("qty", data.total);
		}
		const spare = manual ? (frm.doc.qty || 0) - data.total : 0;
		if ((frm.doc.spare_qty || 0) !== spare) frm.set_value("spare_qty", spare);
	}

	frappe.garment_breakdown = { matrix_html, warnings_html, meta_html, tabs_html, ensure_style, open_editor };

	frappe.ui.form.on("Production Order", {
		manual_qty: apply_quantity_mode,
		qty(frm) {
			if (frm.doc.manual_qty) apply_quantity_mode(frm);
		},
		refresh(frm) {
			render_order_breakdown(frm);
			if (frm.is_new() || !frm.doc.style_no) return;
			const manager = ["System Manager", "Measurement Manager"].some(role => frappe.user.has_role(role));
			if (!manager && !frappe.user.has_role("Measurement Operator")) return;

			frm.add_custom_button(__("Garment Measurement"), () => {
				frappe.route_options = { production_order: frm.doc.name };
				frappe.set_route("garment-measurement");
			});
		},
	});
})();
