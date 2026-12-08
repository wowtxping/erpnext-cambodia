frappe.pages["garment-measurement"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Garment Measurement"),
		single_column: true,
	});
	wrapper.measurement = new GarmentMeasurementPage(page);
};

frappe.pages["garment-measurement"].on_page_show = function (wrapper) {
	const order = frappe.route_options?.production_order;
	if (order) {
		delete frappe.route_options.production_order;
		wrapper.measurement.set_order(order);
	} else if (!wrapper.measurement.options.hidden) {
		wrapper.measurement.load_order();
	}
};

const { call: measurement_call, text_element } = frappe.garment_measurement;

class GarmentMeasurementPage {
	constructor(page) {
		this.root = document.createElement("section");
		this.root.className = "panel measurement-setup";
		this.root.innerHTML = `
			<style>
				.measurement-setup { max-width: 640px; margin: 16px auto; padding: 16px; }
				.measurement-setup label { display: block; margin: 0; }
				.measurement-setup label .form-control { margin-top: 4px; }
				.measurement-setup .measurement-search { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: end; gap: 8px; }
				.measurement-candidates { max-height: 220px; overflow-y: auto; margin-top: 6px; border: 1px solid var(--border-color); border-radius: 8px; }
				.measurement-candidates button { display: block; width: 100%; padding: 8px 10px; text-align: start; white-space: normal; overflow-wrap: anywhere; }
				.measurement-candidates small { display: block; }
				.measurement-setup .measurement-options { display: grid; gap: 12px; margin-top: 12px; }
				.measurement-setup .measurement-options[hidden] { display: none; }
				.measurement-start-actions { display: flex; flex-wrap: wrap; gap: 8px; }
				.measurement-plan-table th:last-child, .measurement-plan-table td:last-child { text-align: end; }
				.measurement-setup .measurement-drafts { display: grid; gap: 6px; }
				.measurement-drafts .btn { white-space: normal; text-align: start; overflow-wrap: anywhere; }

			</style>
			<form class="measurement-search">
				<label><span></span><input class="form-control" type="search" required></label>
				<button class="btn btn-primary" type="submit"></button>
			</form>
			<div class="measurement-candidates" hidden></div>
			<p class="text-muted mt-2 mb-0" role="status"></p>
			<section class="measurement-options" hidden>
				<label><span></span><select class="form-control measurement-order"></select></label>
				<label><span></span><select class="form-control measurement-size"></select></label>
				<label><span></span><input class="form-control measurement-count" type="number" inputmode="numeric" min="1" max="2147483647" step="1" value="12" required></label>
				<label><input type="checkbox" class="measurement-key" checked> <span></span></label>
				<div class="measurement-start-actions">
					<button type="button" class="btn btn-primary measurement-start"></button>
					<button type="button" class="btn btn-default measurement-start-all"></button>
				</div>
				<div class="measurement-drafts"></div>
			</section>
		`;
		page.main[0].append(this.root);
		this.style = this.root.querySelector("input[type=search]");
		this.status = this.root.querySelector("[role=status]");
		this.candidates = this.root.querySelector(".measurement-candidates");
		this.candidate_request = 0;
		this.options = this.root.querySelector(".measurement-options");
		this.order = this.root.querySelector(".measurement-order");
		this.size = this.root.querySelector(".measurement-size");
		this.count = this.root.querySelector(".measurement-count");
		this.key = this.root.querySelector(".measurement-key");
		this.start = this.root.querySelector(".measurement-start");
		this.start_all = this.root.querySelector(".measurement-start-all");
		this.drafts = this.root.querySelector(".measurement-drafts");
		this.request = 0;

		const labels = ["Style Number", "Production Order", "Size", "Sample Count", "Key Measurements Only"];
		this.root.querySelectorAll("label > span").forEach((label, i) => label.textContent = __(labels[i]));
		const form = this.root.querySelector("form");
		form.querySelector("button").textContent = __("Search");
		form.addEventListener("submit", event => {
			event.preventDefault();
			this.close_candidates();
			this.search();
		});
		this.style.addEventListener("input", () => {
			this.close_candidates();
			const query = this.style.value.trim();
			const request = this.candidate_request;
			if (query) this.candidate_timer = setTimeout(() => this.suggest(query, request), 250);
		});
		this.style.addEventListener("keydown", event => {
			if (event.key === "ArrowDown" && !this.candidates.hidden) {
				event.preventDefault();
				this.candidates.querySelector("button")?.focus();
			}
		});
		this.root.addEventListener("keydown", event => {
			if (event.key === "Escape" && !this.candidates.hidden) {
				this.close_candidates();
				this.style.focus();
			}
		});
		this.order.addEventListener("change", () => this.load_order());
		this.start.textContent = __("Single-Size Measurement");
		this.start_all.textContent = __("All-Size Measurement");
		this.start.addEventListener("click", () => this.begin());
		this.start_all.addEventListener("click", () => this.plan_all_sizes());
		page.add_menu_item(__("Measurement Reports"), () => frappe.set_route("List", "Garment Measurement Report"));
		if (["Measurement Manager", "System Manager"].some(role => frappe.user.has_role(role))) {
			page.add_menu_item(__("Size Charts"), () => frappe.set_route("List", "Garment Size Chart"));
			page.add_menu_item(__("Add Size Chart"), () => {
				frappe.garment_size_chart_setup(this.order.value, () => {
					if (!this.options.hidden) this.load_order();
				});
			});
			page.add_menu_item(__("Production Size Breakdown"), () => frappe.set_route("List", "Production Size Breakdown"));
		}
	}

	close_candidates() {
		clearTimeout(this.candidate_timer);
		this.candidate_request++;
		this.candidates.hidden = true;
		this.candidates.replaceChildren();
	}

	async suggest(query, request) {
		try {
			const orders = await measurement_call("search_orders", { style: query });
			if (request !== this.candidate_request || !orders.length) return;
			for (const order of orders) {
				const option = text_element("button", `${order.style_no} · ${order.name}`, "btn btn-default");
				option.type = "button";
				if (order.has_chart) option.append(text_element("small", __("Size chart available"), "text-muted"));
				option.addEventListener("click", () => {
					this.close_candidates();
					this.style.value = order.style_no;
					this.show_orders(orders, order.name);
					this.order.focus();
				});
				this.candidates.append(option);
			}
			this.candidates.hidden = false;
		} catch {
			// The explicit Search action still reports request failures.
		}
	}

	show_orders(orders, selected) {
		this.order.replaceChildren(...orders.map(order => new Option(
			`${order.style_no} · ${order.name}`, order.name,
		)));
		if (selected) this.order.value = selected;
		this.options.hidden = false;
		return this.load_order();
	}

	async search() {
		const request = ++this.request;
		this.options.hidden = true;
		this.status.textContent = __("Searching…");
		try {
			const orders = await measurement_call("search_orders", { style: this.style.value });
			if (request !== this.request) return;
			if (!orders.length) {
				this.status.textContent = __("No matching production orders.");
				return;
			}
			await this.show_orders(orders);
		} catch {
			if (request === this.request) this.status.textContent = __("Search failed. Try again.");
		}
	}

	set_order(name) {
		this.close_candidates();
		this.order.replaceChildren(new Option(name, name));
		this.options.hidden = false;
		return this.load_order();
	}

	async load_order() {
		const request = ++this.request;
		this.start.disabled = true;
		this.start_all.disabled = true;
		this.size.replaceChildren();
		this.drafts.replaceChildren();
		this.status.textContent = __("Loading size charts…");
		try {
			const { charts, drafts } = await measurement_call("get_order_options", { order_name: this.order.value });
			if (request !== this.request) return;
			this.size_charts = new Map(charts.map(chart => [chart.size_code, chart.name]));
			this.size.replaceChildren(...charts.map(chart => new Option(chart.size_code, chart.size_code)));
			this.start.disabled = !charts.length;
			this.start_all.disabled = !charts.length;
			this.status.textContent = charts.length ? "" : __("No size chart has been set up for this style.");
			if (drafts.length) this.drafts.append(text_element("strong", __("My Drafts")));
			for (const draft of drafts) {
				const prefix = draft.measurement_batch ? __("All-Size Measurement") + " · " : "";
				const label = `${prefix}${draft.name} · ${draft.size_code} · ${draft.completed_samples}/${draft.sample_count}`;
				const button = text_element("button", label, "btn btn-default");
				button.type = "button";
				button.addEventListener("click", async () => {
					button.disabled = true;
					try {
						const report = await measurement_call("resume_report", { name: draft.name });
						if (request === this.request) this.open_report(report);
					} finally {
						button.disabled = false;
					}
				});
				this.drafts.append(button);
			}
		} catch {
			if (request === this.request) this.status.textContent = __("Could not load size charts. Search again.");
		}
	}

	async begin() {
		if (!this.count.reportValidity()) return;
		const request = this.request;
		this.start.disabled = true;
		try {
			const report = await measurement_call("start_report", {
				order_name: this.order.value,
				size_chart: this.size_charts.get(this.size.value),
				size_code: this.size.value,
				sample_count: Number(this.count.value),
				key_points_only: this.key.checked,
			});
			if (request === this.request) this.open_report(report);
		} catch {
			if (request === this.request) await this.load_order();
		} finally {
			if (request === this.request) this.start.disabled = false;
		}
	}

	async plan_all_sizes() {
		const request = this.request;
		const order_name = this.order.value;
		this.start_all.disabled = true;
		try {
			const plan = await measurement_call("get_all_size_plan", { order_name });
			if (request === this.request) this.show_all_size_plan(order_name, plan);
		} finally {
			if (request === this.request) this.start_all.disabled = false;
		}
	}

	show_all_size_plan(order_name, plan) {
		const batch_id = crypto.randomUUID();
		const dialog = new frappe.ui.Dialog({
			title: __("All-Size Measurement"),
			fields: [],
		});
		const table = text_element("table", "", "table table-sm measurement-plan-table");
		const head = table.createTHead().insertRow();
		for (const text of [__("Size"), __("Sample Count")]) head.append(text_element("th", text));
		const body = table.createTBody();
		for (const row of plan) {
			body.insertRow().append(text_element("td", row.size_code), text_element("td", row.sample_count));
		}
		const total = plan.reduce((count, row) => count + row.sample_count, 0);
		table.createTFoot().insertRow().append(text_element("th", __("Total")), text_element("th", total));
		dialog.body.append(table);
		if (plan.some(row => row.sample_count > 1)) {
			dialog.body.append(text_element("p", __("For each size with at least two pieces, inspect only key measurements on the second piece."), "text-muted mb-0"));
		}
		dialog.$wrapper.one("hidden.bs.modal", () => dialog.$wrapper.remove());
		dialog.set_primary_action(__("Start Measurement"), async () => {
			const button = dialog.get_primary_btn();
			button.prop("disabled", true);
			try {
				const report = await measurement_call("start_all_sizes", { order_name, batch_id, expected_plan: plan });
				if (!dialog.display) return;
				dialog.$wrapper.one("hidden.bs.modal", () => this.open_report(report));
				dialog.hide();
			} finally {
				button.prop("disabled", false);
			}
		});
		dialog.show();
	}

	open_report(report) {
		frappe.garment_measurement.open_report(report, () => {
			if (this.order.value === report.production_order && !this.options.hidden) this.load_order();
		});
	}
}
