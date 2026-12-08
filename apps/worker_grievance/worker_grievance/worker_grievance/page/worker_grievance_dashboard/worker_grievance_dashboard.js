frappe.pages["worker-grievance-dashboard"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("匿名举报处理看板"),
		single_column: true,
	});

	wrapper.grievance_dashboard = new GrievanceDashboard(page);
	wrapper.grievance_dashboard._skip_next_show = true;
};

frappe.pages["worker-grievance-dashboard"].on_page_show = function (wrapper) {
	if (wrapper.grievance_dashboard) {
		if (wrapper.grievance_dashboard._skip_next_show) {
			wrapper.grievance_dashboard._skip_next_show = false;
			return;
		}
		wrapper.grievance_dashboard.refresh();
	}
};

class GrievanceDashboard {
	constructor(page) {
		this.page = page;
		this.from_date = frappe.datetime.add_months(frappe.datetime.get_today(), -12);
		this.to_date = frappe.datetime.get_today();
		this.inject_style();
		this.build();
		this.refresh();
	}

	inject_style() {
		if (document.getElementById("wg-dashboard-style")) return;
		const style = document.createElement("style");
		style.id = "wg-dashboard-style";
		style.textContent = `
			.wg-dash { padding-bottom: 40px; }
			.wg-toolbar { display:flex; flex-wrap:wrap; gap:8px; align-items:center; margin-bottom:16px; }
			.wg-kpis { display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:12px; margin-bottom:18px; }
			.wg-kpi { background:var(--card-bg,#fff); border:1px solid var(--border-color,#e5e7eb); border-radius:12px; padding:14px 16px; }
			.wg-kpi .label { font-size:12px; color:var(--text-muted,#6b7280); margin-bottom:6px; }
			.wg-kpi .value { font-size:26px; font-weight:700; line-height:1.1; }
			.wg-kpi .hint { font-size:11px; color:var(--text-muted,#9ca3af); margin-top:4px; }
			.wg-kpi.pending { border-top:3px solid #f59e0b; }
			.wg-kpi.investigating { border-top:3px solid #3b82f6; }
			.wg-kpi.resolved { border-top:3px solid #10b981; }
			.wg-kpi.closed { border-top:3px solid #6b7280; }
			.wg-kpi.alert { border-top:3px solid #ef4444; }
			.wg-columns { display:grid; grid-template-columns:repeat(auto-fit,minmax(320px,1fr)); gap:16px; }
			.wg-panel { background:var(--card-bg,#fff); border:1px solid var(--border-color,#e5e7eb); border-radius:12px; padding:16px; }
			.wg-panel h4 { margin:0 0 12px; font-size:14px; font-weight:600; }
			.wg-bar-row { display:grid; grid-template-columns:minmax(90px,42%) 1fr 44px; gap:8px; align-items:center; margin-bottom:8px; font-size:12px; }
			.wg-bar-track { background:#f3f4f6; border-radius:99px; height:10px; overflow:hidden; }
			.wg-bar-fill { height:100%; background:#2563eb; border-radius:99px; }
			.wg-bar-value { text-align:right; color:var(--text-muted,#6b7280); }
			.wg-empty { color:var(--text-muted,#6b7280); font-size:12px; padding:12px 0; }
			.wg-note { font-size:11px; color:var(--text-muted,#6b7280); margin-top:12px; line-height:1.6; }
			.wg-trend { display:flex; gap:10px; align-items:flex-end; height:150px; padding-top:8px; }
			.wg-trend-col { flex:1; display:flex; flex-direction:column; align-items:center; gap:6px; }
			.wg-trend-bars { display:flex; gap:3px; align-items:flex-end; height:110px; }
			.wg-trend-bar { width:12px; border-radius:4px 4px 0 0; background:#93c5fd; min-height:2px; }
			.wg-trend-bar.closed { background:#10b981; }
			.wg-trend-label { font-size:10px; color:var(--text-muted,#6b7280); white-space:nowrap; }
			@media (max-width: 600px) {
				.wg-kpi .value { font-size:22px; }
				.wg-panel { padding:12px; }
			}
		`;
		document.head.appendChild(style);
	}

	build() {
		this.$body = $('<div class="wg-dash"></div>').appendTo(this.page.main);
		this.$body.html(`
			<div class="wg-toolbar">
				<div class="wg-range"></div>
				<button class="btn btn-default btn-sm wg-refresh">${__("刷新")}</button>
				<button class="btn btn-primary btn-sm wg-open-list">${__("打开举报列表")}</button>
			</div>
			<div class="wg-kpis"></div>
			<div class="wg-columns">
				<div class="wg-panel">
					<h4>${__("按类别")}</h4>
					<div class="wg-categories"></div>
				</div>
				<div class="wg-panel">
					<h4>${__("近 6 个月趋势")}</h4>
					<div class="wg-trend"></div>
				</div>
			</div>
			<div class="wg-note">${__(
				"统计仅基于举报记录的时间、状态与类别，不读取举报内容。超时口径：待处理超过 2 天、调查中超过 14 天。"
			)}</div>
		`);

		this.date_range = frappe.ui.form.make_control({
			df: { fieldtype: "DateRange", fieldname: "range", label: __("接收时间") },
			parent: this.$body.find(".wg-range"),
			render_input: true,
		});
		this.date_range.set_value([this.from_date, this.to_date]);

		this.$body.find(".wg-refresh").on("click", () => this.refresh());
		this.$body.find(".wg-open-list").on("click", () =>
			frappe.set_route("List", "Worker Grievance")
		);
	}

	async refresh() {
		const range = this.date_range.get_value();
		if (Array.isArray(range) && range.length === 2) {
			this.from_date = range[0];
			this.to_date = range[1];
		}
		this.$body.find(".wg-kpis").html(`<div class="wg-empty">${__("加载中…")}</div>`);
		try {
			const data = await frappe.xcall("worker_grievance.api.grievance_stats", {
				from_date: this.from_date,
				to_date: this.to_date,
			});
			this.render(data);
		} catch (error) {
			this.$body
				.find(".wg-kpis")
				.html(`<div class="wg-empty">${__("无法加载统计，请确认当前账号具有合规专员权限。")}</div>`);
		}
	}

	render(data) {
		const status = data.by_status || {};
		const total = data.total || 0;
		const kpis = [
			{ cls: "", label: __("举报总数"), value: total },
			{ cls: "pending", label: __("待处理"), value: status["待处理"] || 0 },
			{ cls: "investigating", label: __("调查中"), value: status["调查中"] || 0 },
			{ cls: "resolved", label: __("已解决"), value: status["已解决"] || 0 },
			{ cls: "closed", label: __("已关闭"), value: status["已关闭"] || 0 },
			{
				cls: "",
				label: __("结案率"),
				value: `${data.closure_rate || 0}%`,
				hint: __("已关闭 / 总数"),
			},
			{
				cls: "",
				label: __("平均首次回复"),
				value: data.avg_first_response_days == null ? "—" : `${data.avg_first_response_days}`,
				hint: __("天"),
			},
			{
				cls: "",
				label: __("平均结案"),
				value: data.avg_close_days == null ? "—" : `${data.avg_close_days}`,
				hint: __("天"),
			},
			{
				cls: "alert",
				label: __("超时未处理"),
				value: (data.overdue?.pending || 0) + (data.overdue?.investigating || 0),
				hint: __("待处理 >2 天 / 调查中 >14 天"),
			},
		];
		this.$body.find(".wg-kpis").html(
			kpis
				.map(
					(kpi) => `
				<div class="wg-kpi ${kpi.cls}">
					<div class="label">${frappe.utils.escape_html(kpi.label)}</div>
					<div class="value">${frappe.utils.escape_html(String(kpi.value))}</div>
					${kpi.hint ? `<div class="hint">${frappe.utils.escape_html(kpi.hint)}</div>` : ""}
				</div>`
				)
				.join("")
		);

		const categories = data.by_category || [];
		const max = Math.max(1, ...categories.map((row) => row.count || 0));
		this.$body.find(".wg-categories").html(
			categories.length
				? categories
						.map((row) => {
							const label = frappe.utils.escape_html(row.category || __("未分类"));
							const width = Math.round(((row.count || 0) / max) * 100);
							return `
							<div class="wg-bar-row">
								<div>${label}</div>
								<div class="wg-bar-track"><div class="wg-bar-fill" style="width:${width}%"></div></div>
								<div class="wg-bar-value">${row.count || 0}</div>
							</div>`;
						})
						.join("")
				: `<div class="wg-empty">${__("暂无数据")}</div>`
		);

		const monthly = data.monthly || [];
		const monthMax = Math.max(1, ...monthly.map((row) => row.total || 0));
		this.$body.find(".wg-trend").html(
			monthly.length
				? monthly
						.map((row) => {
							const totalHeight = Math.max(2, Math.round(((row.total || 0) / monthMax) * 100));
							const closedHeight = Math.max(
								0,
								Math.round(((row.closed || 0) / monthMax) * 100)
							);
							return `
							<div class="wg-trend-col" title="${frappe.utils.escape_html(row.month)}: ${row.total}">
								<div class="wg-trend-bars">
									<div class="wg-trend-bar" style="height:${totalHeight}px"></div>
									<div class="wg-trend-bar closed" style="height:${closedHeight}px"></div>
								</div>
								<div class="wg-trend-label">${frappe.utils.escape_html(row.month)}</div>
							</div>`;
						})
						.join("")
				: `<div class="wg-empty">${__("暂无数据")}</div>`
		);
	}
}
