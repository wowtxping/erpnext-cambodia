frappe.pages["export-dispatch"].on_page_load = (wrapper) => {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("出货派车看板"), single_column: true });
	const metrics = [
		["trucks", "已派卡车"],
		["export_pos", "出口 PO"],
		["actual_cartons", "实际出口箱数"],
		["actual_pieces", "实际出口件数"],
		["missing_invoices", "未收货代费发票"],
		["unpaid_freight", "未付货代费"],
		["invoice_overdue", "发票已超期"],
		["payment_overdue", "付款已超期"],
	];
	const labels = Object.fromEntries([["queue", "待出货派车单"], ...metrics]);
	const state = { period: "day", date: "", metric: "queue", page: 1 };
	let request = 0;

	const el = (tag, attrs, text) => {
		const node = document.createElement(tag);
		for (const [key, value] of Object.entries(attrs || {})) node.setAttribute(key, value);
		if (text !== undefined) node.textContent = text;
		return node;
	};
	const root = el("section", {class: "export-dispatch-page"});
	page.main.append(root);
	const style = el("style", {}, [
		".export-dispatch-page { padding:16px 0; color:var(--text-color) }",
		".export-dispatch-controls { display:flex; flex-wrap:wrap; gap:12px; align-items:flex-end }",
		".export-dispatch-controls label { flex:1 1 150px; max-width:250px; margin:0 }",
		".export-dispatch-controls label span { display:block; margin-bottom:4px; color:var(--text-muted) }",
		".export-dispatch-range { color:var(--text-muted); margin:12px 0 }",
		".export-dispatch-metrics { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:10px; margin:12px 0 22px }",
		".export-dispatch-card { background:var(--card-bg,#fff); border:1px solid var(--border-color,#dbe1e8);",
		"  border-radius:8px; padding:10px 12px; text-align:left; color:inherit; min-width:0 }",
		".export-dispatch-card span,.export-dispatch-card strong { display:block; overflow-wrap:anywhere }",
		".export-dispatch-card strong { font-size:1.35rem; font-variant-numeric:tabular-nums }",
		".export-dispatch-card[aria-pressed=true] { border-color:var(--primary); box-shadow:inset 0 0 0 1px var(--primary) }",
		".export-dispatch-card.is-overdue strong,.export-dispatch-due { color:var(--red-600,#b42318) }",
		".export-dispatch-panel { border:1px solid var(--border-color,#dbe1e8); border-radius:8px; padding:12px }",
		".export-dispatch-list-head { display:flex; gap:8px; justify-content:space-between; align-items:center; flex-wrap:wrap }",
		".export-dispatch-list-head h4 { margin:0 }",
		".export-dispatch-items { list-style:none; margin:0; padding:0 }",
		".export-dispatch-record { padding:12px 0; border-bottom:1px solid var(--border-color,#dbe1e8); overflow-wrap:anywhere }",
		".export-dispatch-record:last-child { border-bottom:0 }",
		".export-dispatch-record strong,.export-dispatch-record span { margin-right:8px }",
		".export-dispatch-line { margin:4px 0 0; color:var(--text-muted) }",
		".export-dispatch-pages { display:flex; justify-content:flex-end; align-items:center; flex-wrap:wrap; gap:8px; margin-top:8px }",
		"@media(max-width:680px) { .export-dispatch-metrics { grid-template-columns:repeat(2,minmax(0,1fr)) } }",
	].join("\n"));
	root.append(style);

	const controls = el("div", {class:"export-dispatch-controls"});
	const period = el("select", {class:"form-control"});
	for (const [value, label] of [["day","按天"],["week","按周"],["month","按月"]]) {
		period.append(el("option", {value}, __(label)));
	}
	const day = el("input", {class:"form-control",type:"date"});
	const addField = (label, field) => {
		const container = el("label");
		container.append(el("span", {}, __(label)), field);
		controls.append(container);
	};
	addField("统计周期", period);
	addField("基准日期", day);
	const refresh = el("button", {type:"button",class:"btn btn-default"}, __("刷新"));
	controls.append(refresh);
	const range = el("p", {class:"export-dispatch-range"});
	const cards = el("div", {class:"export-dispatch-metrics"});
	const cardButtons = new Map();
	for (const [metric, label] of metrics) {
		const button = el("button", {type:"button",class:"export-dispatch-card","aria-pressed":"false"});
		const number = el("strong", {}, "—");
		button.append(el("span", {}, __(label)), number);
		button.addEventListener("click", () => select(metric));
		cardButtons.set(metric, {button, number});
		cards.append(button);
	}

	const panel = el("section", {class:"export-dispatch-panel"});
	const listHead = el("div", {class:"export-dispatch-list-head"});
	const listTitle = el("h4", {}, __(labels.queue));
	const queue = el("button", {type:"button",class:"btn btn-default btn-sm","aria-pressed":"true"}, __(labels.queue));
	listHead.append(listTitle, queue);
	const status = el("p", {role:"status","aria-live":"polite"});
	const entries = el("ul", {class:"export-dispatch-items"});
	const pages = el("div", {class:"export-dispatch-pages"});
	const previous = el("button", {type:"button",class:"btn btn-default btn-sm"}, __("上一页"));
	const pageLabel = el("span");
	const next = el("button", {type:"button",class:"btn btn-default btn-sm"}, __("下一页"));
	previous.disabled = true;
	next.disabled = true;
	pages.append(previous, pageLabel, next);
	panel.append(listHead, status, entries, pages);
	root.append(controls, range, cards, panel);

	const format = (value) => Number(value || 0).toLocaleString();
	const link = (row) => el("a", {href:"/desk/export-truck-dispatch/" + encodeURIComponent(row.name)}, row.voucher_number || row.name);
	const labelValue = (label, value) => __(label) + " " + value;
	const show = (data) => {
		day.value = data.anchor;
		state.date = data.anchor;
		range.textContent = data.start === data.end ? data.start : data.start + " – " + data.end;
		for (const [key,{button,number}] of cardButtons) {
			number.textContent = format(data.counts[key]);
			button.classList.toggle("is-overdue", key.endsWith("_overdue") && !!data.counts[key]);
		}
		status.textContent = data.rows.length ? "" : __("没有符合条件的单据");
		for (const row of data.rows) {
			const item = el("li", {class:"export-dispatch-record"});
			if (state.metric === "export_pos") {
				item.append(el("strong", {}, (row.customer ? row.customer + " · " : "") + row.export_po));
				item.append(el("p", {class:"export-dispatch-line"}, [
					labelValue("实际箱数", format(row.actual_cartons)), labelValue("实际件数", format(row.actual_pieces)),
				].join(" · ")));
				const refs = el("div");
				for (const dispatch of row.dispatches) {
					const ref = el("span");
					ref.append(link(dispatch));
					refs.append(ref);
				}
				item.append(refs);
			} else {
				const title = el("strong");
				title.append(link(row));
				item.append(title, el("span", {}, __(row.status === "Shipped" ? "已出货" : "已派车")));
				item.append(el("p", {class:"export-dispatch-line"}, [
					labelValue("派车日期", row.dispatch_date),
					row.shipped_on ? labelValue("出货日期", row.shipped_on) : "",
					row.carrier_name, labelValue("卡车", format(row.truck_count)),
				].filter(Boolean).join(" · ")));
				item.append(el("p", {class:"export-dispatch-line"}, [...row.customers, ...row.styles, ...row.orders].join(" · ")));
				const shipped = row.status === "Shipped";
				item.append(el("p", {class:"export-dispatch-line"}, [
					labelValue(shipped ? "实际箱数" : "预计箱数", format(shipped ? row.actual_cartons : row.planned_cartons)),
					labelValue(shipped ? "实际件数" : "预计件数", format(shipped ? row.actual_pieces : row.planned_pieces)),
					row.missing_invoice ? __("未收发票") : "",
					row.unpaid_freight ? __("未付货代费") : "",
				].filter(Boolean).join(" · ")));
				if (row.invoice_overdue || row.payment_overdue) {
					item.append(el("p", {class:"export-dispatch-due"}, [
						row.invoice_overdue ? __("发票已超期") : "",
						row.payment_overdue ? __("付款已超期") : "",
					].filter(Boolean).join(" · ")));
				}
			}
			entries.append(item);
		}
		pageLabel.textContent = labelValue("页", data.page);
		previous.disabled = data.page <= 1;
		next.disabled = !data.has_next;
	};

	async function load() {
		const current = ++request;
		listTitle.textContent = __(labels[state.metric]);
		for (const [key,{button}] of cardButtons) button.setAttribute("aria-pressed", String(state.metric === key));
		queue.setAttribute("aria-pressed", String(state.metric === "queue"));
		entries.replaceChildren();
		previous.disabled = true;
		next.disabled = true;
		status.textContent = __("正在读取单据…");
		try {
			const data = await frappe.xcall("knitwear_shipping.dispatch_dashboard.get_dashboard", {
				period: state.period, anchor: state.date, metric: state.metric, page: state.page,
			});
			if (current === request) show(data);
		} catch {
			if (current === request) status.textContent = __("读取失败，请检查权限后刷新。");
		}
	}

	function select(metric) {
		state.metric = metric;
		state.page = 1;
		load();
	}
	const changeFilter = () => {
		state.period = period.value;
		state.date = day.value;
		state.page = 1;
		load();
	};
	period.addEventListener("change", changeFilter);
	day.addEventListener("change", changeFilter);
	refresh.addEventListener("click", changeFilter);
	queue.addEventListener("click", () => select("queue"));
	previous.addEventListener("click", () => { state.page -= 1; load(); });
	next.addEventListener("click", () => { state.page += 1; load(); });
	load();
};
