/* 中转仓数据看板：筛选 → 总数 → 织机 / 缝盘 / 后整 → 组别排行 → 按维度汇总（可展开、点开看明细、导出 Excel） */
frappe.pages["transit-stats"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("中转仓数据看板"), single_column: true });
	wrapper.transit_stats = new TransitStats(page);
};

frappe.pages["transit-stats"].on_page_show = function (wrapper) {
	if (wrapper.transit_stats && wrapper.transit_stats.ready) wrapper.transit_stats.load();
};

const TS_API = "transit_warehouse.stats.";
const TS_STAGES = ["织机", "缝盘", "后整"];
const TS_STAGE_CLASS = { 织机: "knit", 缝盘: "link", 后整: "fin" };
const TS_PRESETS = [
	["work_group", "style", "work_process"],
	["work_group", "style"],
	["style", "work_process", "work_group"],
	["work_process", "work_group"],
	["day", "work_group"],
];
const TS_DIM_LABEL = { work_group: "组别", style: "款号", work_process: "工序", stage: "类别", customer: "客户", day: "日期", month: "月份" };
// 日期颜色：同一色系由浅到深，越新越深（同一天在整张表里颜色一样）
const TS_DAY_RAMP = ["#e0f2fe", "#bae6fd", "#7dd3fc", "#38bdf8", "#0ea5e9", "#0284c7", "#075985"];
const TS_WEEKDAY = ["日", "一", "二", "三", "四", "五", "六"];
// 手机上隐藏的列
const TS_OPTIONAL = { count: 1, transit: 1, transferred: 1, rate: 1 };

function ts_esc(v) {
	return frappe.utils.escape_html(v == null ? "" : String(v));
}

function ts_num(v) {
	if (v == null || v === "") return "-";
	return Number(v).toLocaleString("en-US");
}

function ts_inject_css() {
	if (document.getElementById("ts-css")) return;
	$('<style id="ts-css">').html(`
.ts-wrap { display: flex; flex-direction: column; gap: 12px; padding: 8px 2px 40px; color: #0f172a; }
.ts-filters { background: #fff; border: 1px solid #e2e8f0; border-radius: 14px; padding: 10px; display: flex; flex-direction: column; gap: 8px; }
.ts-frow { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.ts-seg { display: inline-flex; border: 1px solid #cbd5e1; border-radius: 10px; overflow: hidden; height: 36px; flex-shrink: 0; }
.ts-seg button { border: 0; background: #fff; padding: 0 11px; font-size: 13.5px; font-weight: 600; color: #475569; white-space: nowrap; }
.ts-seg button + button { border-left: 1px solid #cbd5e1; }
.ts-seg button.active { background: #1e293b; color: #fff; }
.ts-seg.mode button.active { background: #2563eb; }
.ts-btn { height: 36px; border-radius: 10px; border: 1px solid #cbd5e1; background: #fff; padding: 0 12px; font-size: 13.5px; font-weight: 600;
	color: #334155; white-space: nowrap; max-width: 100%; overflow: hidden; text-overflow: ellipsis; }
.ts-btn[aria-pressed="true"] { border-color: #2563eb; background: #eff6ff; color: #1d4ed8; }
.ts-btn.primary { background: #0f766e; border-color: #0f766e; color: #fff; }
.ts-text { flex: 1 1 180px; min-width: 0; height: 36px; font-size: 14.5px; }
.ts-reset { height: 36px; border: 0; background: transparent; color: #64748b; font-size: 13px; padding: 0 6px; }
.ts-hint { font-size: 12px; color: #64748b; line-height: 1.5; }
.ts-hint b { color: #334155; }
.ts-kpis { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 10px; }
.ts-kpi { background: #fff; border: 1px solid #e2e8f0; border-radius: 14px; padding: 10px 12px; min-width: 0; }
.ts-kpi label { display: block; margin: 0; font-size: 12px; color: #64748b; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.ts-kpi b { display: block; font-size: 24px; font-weight: 800; font-variant-numeric: tabular-nums; line-height: 1.25; white-space: nowrap; }
.ts-kpi.owed b { color: #dc2626; }
.ts-kpi.good b { color: #16a34a; }
.ts-kpi small { font-size: 11.5px; color: #94a3b8; }
.ts-stages { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
.ts-stage { border-radius: 14px; padding: 10px 12px; color: #fff; border: 2px solid transparent; text-align: left; min-width: 0; }
.ts-stage.knit { background: #2563eb; } .ts-stage.link { background: #7c3aed; } .ts-stage.fin { background: #0d9488; }
.ts-stage.dim { opacity: .45; }
.ts-stage.on { border-color: #0f172a; box-shadow: 0 0 0 2px #fff inset; }
.ts-stage-top { display: flex; justify-content: space-between; align-items: baseline; gap: 6px; }
.ts-stage-top b { font-size: 17px; font-weight: 800; }
.ts-stage-top span { font-size: 12px; opacity: .9; white-space: nowrap; }
.ts-stage-nums { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 4px; margin-top: 6px; font-variant-numeric: tabular-nums; }
.ts-stage-nums div { min-width: 0; } .ts-stage-nums label { display: block; margin: 0; font-size: 11px; opacity: .85; }
.ts-stage-nums b { font-size: 17px; font-weight: 800; white-space: nowrap; }
.ts-stage-bar { height: 4px; border-radius: 4px; background: rgba(255,255,255,.3); margin-top: 8px; overflow: hidden; }
.ts-stage-bar span { display: block; height: 100%; background: #fff; border-radius: 4px; }
.ts-main { display: grid; grid-template-columns: 300px minmax(0, 1fr); gap: 12px; align-items: start; }
.ts-card { background: #fff; border: 1px solid #e2e8f0; border-radius: 14px; overflow: hidden; min-width: 0; }
.ts-card-head { padding: 10px 12px; border-bottom: 1px solid #e2e8f0; display: flex; flex-wrap: wrap; gap: 8px; align-items: center; justify-content: space-between; }
.ts-card-title { font-weight: 800; font-size: 15px; }
.ts-card-title small { font-weight: 600; color: #64748b; font-size: 12px; margin-left: 6px; }
.ts-rank { padding: 6px 10px 10px; display: flex; flex-direction: column; }
.ts-rank-row { display: grid; grid-template-columns: 74px minmax(0, 1fr) 58px; gap: 8px; align-items: center; padding: 6px 4px; border: 0;
	background: transparent; text-align: left; border-radius: 8px; }
.ts-rank-row:hover { background: #f8fafc; }
.ts-rank-name { font-weight: 800; font-size: 13.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.ts-rank-name small { display: block; font-weight: 600; color: #94a3b8; font-size: 11px; }
.ts-rank-track { height: 10px; }
.ts-rank-track span { display: block; height: 10px; border-radius: 0 4px 4px 0; background: #ef4444; min-width: 3px; }
.ts-rank.flow .ts-rank-track span { background: #2563eb; }
.ts-rank-val { text-align: right; font-weight: 800; font-size: 13.5px; font-variant-numeric: tabular-nums; }
.ts-dims { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.ts-dims > span { font-size: 12.5px; color: #64748b; font-weight: 600; }
.ts-chip { height: 30px; border-radius: 999px; border: 1px solid #cbd5e1; background: #fff; padding: 0 11px; font-size: 12.5px; font-weight: 700; color: #475569; white-space: nowrap; }
.ts-chip.active { background: #1e293b; border-color: #1e293b; color: #fff; }
.ts-tools { display: flex; gap: 6px; }
.ts-tools button { height: 30px; font-size: 12.5px; border-radius: 8px; border: 1px solid #cbd5e1; background: #fff; padding: 0 10px; color: #475569; font-weight: 600; }
.ts-table-wrap { overflow-x: auto; }
.ts-table { width: 100%; border-collapse: collapse; font-size: 13.5px; font-variant-numeric: tabular-nums; }
.ts-table th { position: sticky; top: 0; background: #f8fafc; color: #475569; font-weight: 700; font-size: 12.5px; padding: 8px; text-align: right; white-space: nowrap;
	border-bottom: 1px solid #e2e8f0; }
.ts-table th.l, .ts-table td.l { text-align: left; }
.ts-table td { padding: 8px; text-align: right; border-bottom: 1px solid #f1f5f9; white-space: nowrap; }
.ts-table tr.node { cursor: pointer; }
.ts-table tr.node:hover td { background: #f8fafc; }
.ts-table tr.d0 td { font-weight: 700; }
.ts-table tr.d0 td.l { font-weight: 800; }
.ts-table tr.d1 td.l { padding-left: 26px; } .ts-table tr.d2 td.l { padding-left: 46px; }
.ts-table td.l { max-width: 260px; overflow: hidden; text-overflow: ellipsis; }
.ts-table td.l small { color: #94a3b8; font-weight: 600; margin-right: 4px; font-size: 11px; }
.ts-caret { display: inline-block; width: 14px; color: #94a3b8; font-size: 11px; }
.ts-table td.owed { color: #dc2626; font-weight: 700; }
.ts-table td.zero { color: #cbd5e1; }
.ts-table td.ok { color: #16a34a; }
.ts-table tfoot td { font-weight: 800; background: #f8fafc; border-top: 2px solid #e2e8f0; }
.ts-table tr.day td { background: #fbfdff; font-size: 12.5px; border-bottom-color: #f1f5f9; }
.ts-table tr.day:hover td { background: #f1f5f9; }
.ts-table tr.day td.l { padding-left: 34px; }
.ts-table tr.day.dd1 td.l { padding-left: 54px; } .ts-table tr.day.dd2 td.l { padding-left: 74px; }
.ts-day { display: inline-block; min-width: 50px; text-align: center; padding: 2px 8px; border-radius: 6px; font-weight: 700; font-size: 12px;
	font-variant-numeric: tabular-nums; }
.ts-day-n { color: #64748b; font-size: 11.5px; margin-left: 6px; }
.ts-legend { display: inline-flex; align-items: center; gap: 3px; font-size: 11.5px; color: #64748b; font-weight: 600; }
.ts-legend i { display: inline-block; width: 14px; height: 10px; border-radius: 3px; }
.ts-more { font-size: 11px; color: #94a3b8; font-weight: 600; margin-left: 4px; }
.ts-empty { color: #94a3b8; text-align: center; padding: 30px 8px; font-size: 13.5px; }
.ts-loading { color: #64748b; text-align: center; padding: 30px 0; }
.ts-pick-stage { font-weight: 800; margin: 10px 0 6px; font-size: 13.5px; }
.ts-pick-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(58px, 1fr)); gap: 6px; }
.ts-pick-grid button { height: 36px; font-weight: 700; }
.ts-dim-list { display: flex; flex-direction: column; gap: 6px; }
.ts-dim-list button { display: flex; align-items: center; gap: 10px; height: 44px; border-radius: 10px; border: 1px solid #cbd5e1; background: #fff; padding: 0 12px;
	font-weight: 700; font-size: 15px; color: #334155; }
.ts-dim-list button.on { border-color: #2563eb; background: #eff6ff; color: #1d4ed8; }
.ts-dim-list button i { font-style: normal; width: 22px; height: 22px; border-radius: 50%; background: #e2e8f0; color: #475569; display: inline-flex;
	align-items: center; justify-content: center; font-size: 12px; }
.ts-dim-list button.on i { background: #2563eb; color: #fff; }
.ts-detail { max-height: 60vh; overflow: auto; }
.ts-detail .ts-table td, .ts-detail .ts-table th { font-size: 12.5px; padding: 6px; }
.ts-detail a { font-weight: 700; }
.ts-tag { display: inline-block; font-size: 11px; font-weight: 700; padding: 1px 6px; border-radius: 999px; background: #f1f5f9; color: #334155; }
.ts-tag.go { background: #fef3c7; color: #92400e; } .ts-tag.ok { background: #dcfce7; color: #166534; }
.ts-tag.out { background: #ede9fe; color: #6d28d9; } .ts-tag.in { background: #dbeafe; color: #1d4ed8; }
@media (max-width: 1100px) {
	.ts-kpis { grid-template-columns: repeat(3, minmax(0, 1fr)); }
	.ts-main { grid-template-columns: minmax(0, 1fr); }
}
@media (max-width: 640px) {
	.ts-wrap { gap: 10px; }
	.ts-filters { padding: 8px; }
	.ts-frow { gap: 6px; }
	.ts-seg { height: 34px; } .ts-seg button { padding: 0 9px; font-size: 13px; }
	.ts-btn { height: 34px; padding: 0 10px; font-size: 13px; }
	.ts-frow.r1 .ts-seg.mode { flex: 1 1 100%; } .ts-frow.r1 .ts-seg.mode button { flex: 1; }
	.ts-frow.r1 .ts-seg.period { flex: 1 1 auto; } .ts-frow.r1 .ts-seg.period button { flex: 1; }
	.ts-text { flex-basis: 100%; }
	.ts-kpis { gap: 6px; } .ts-kpi { padding: 8px; border-radius: 12px; } .ts-kpi b { font-size: 19px; } .ts-kpi label { font-size: 11px; }
	.ts-stages { gap: 6px; } .ts-stage { padding: 8px; } .ts-stage-top { flex-direction: column; gap: 0; } .ts-stage-top b { font-size: 15px; }
	.ts-stage-nums { grid-template-columns: minmax(0, 1fr); gap: 1px; }
	.ts-stage-nums div { display: flex; justify-content: space-between; align-items: baseline; gap: 4px; }
	.ts-stage-nums b { font-size: 14px; }
	.ts-table .opt { display: none; }
	.ts-table { font-size: 13px; } .ts-table td, .ts-table th { padding: 8px 5px; }
	.ts-table td.l { max-width: 150px; }
	.ts-table td.l small { display: none; }
	.ts-table tr.day td.l { padding-left: 22px; } .ts-table tr.day.dd1 td.l { padding-left: 32px; } .ts-table tr.day.dd2 td.l { padding-left: 42px; }
	.ts-legend { display: none; }
	.ts-table tr.d1 td.l { padding-left: 16px; } .ts-table tr.d2 td.l { padding-left: 28px; }
	.ts-card-head { padding: 8px 10px; }
}
`).appendTo(document.head);
}

class TransitStats {
	constructor(page) {
		ts_inject_css();
		this.page = page;
		this.filters = this.defaults();
		this.expanded = new Set();
		this.data = null;
		this.seq = 0;
		page.set_secondary_action(__("刷新"), () => this.load(), "refresh");
		page.set_primary_action(__("导出 Excel"), () => this.exportXlsx(), "download");
		page.add_menu_item(__("回到中转仓（发货 / 收货）"), () => frappe.set_route("transit-home"));
		this.render();
		this.ready = true;
		this.load();
	}

	defaults() {
		return {
			mode: "batch", period: "", from_date: "", to_date: "", stages: [], work_groups: [], processes: [], text: "",
			status: "all", dims: TS_PRESETS[0].slice(),
		};
	}

	render() {
		const $w = $('<div class="ts-wrap"></div>').appendTo(this.page.body);
		$w.html(`
			<div class="ts-filters">
				<div class="ts-frow r1">
					<div class="ts-seg mode">
						<button type="button" data-v="batch">${__("按外发批次")}</button>
						<button type="button" data-v="flow">${__("按发生日期")}</button>
					</div>
					<div class="ts-seg period">
						<button type="button" data-v="">${__("全部")}</button>
						<button type="button" data-v="today">${__("今天")}</button>
						<button type="button" data-v="week">${__("本周")}</button>
						<button type="button" data-v="month">${__("本月")}</button>
					</div>
					<button type="button" class="ts-btn ts-date" aria-pressed="false">${__("自选日期")}</button>
				</div>
				<div class="ts-frow">
					<input type="search" class="form-control ts-text" placeholder="${__("搜索款号 / 生产单号")}">
					<button type="button" class="ts-btn ts-group" aria-pressed="false">${__("组别")}</button>
					<button type="button" class="ts-btn ts-process" aria-pressed="false">${__("工序")}</button>
					<div class="ts-seg status">
						<button type="button" data-v="all">${__("全部")}</button>
						<button type="button" data-v="open">${__("有欠数")}</button>
						<button type="button" data-v="done">${__("已收齐")}</button>
					</div>
					<button type="button" class="ts-reset">${__("重置")}</button>
				</div>
				<div class="ts-hint"></div>
			</div>
			<div class="ts-kpis"></div>
			<div class="ts-stages"></div>
			<div class="ts-main">
				<div class="ts-card ts-rank-card"><div class="ts-card-head"><div class="ts-card-title ts-rank-title"></div></div><div class="ts-rank"></div></div>
				<div class="ts-card">
					<div class="ts-card-head">
						<div class="ts-dims"></div>
						<div class="ts-tools"><span class="ts-legend"></span><button type="button" class="ts-expand">${__("全部展开")}</button><button type="button" class="ts-collapse">${__("收起")}</button></div>
					</div>
					<div class="ts-table-wrap"><div class="ts-loading">${__("加载中…")}</div></div>
				</div>
			</div>
		`);
		this.$w = $w;
		let timer;
		$w.on("input", ".ts-text", (e) => {
			clearTimeout(timer);
			timer = setTimeout(() => { this.filters.text = e.target.value.trim(); this.load(); }, 300);
		});
		$w.on("click", ".ts-seg.mode button", (e) => { this.filters.mode = $(e.currentTarget).attr("data-v"); this.load(); });
		$w.on("click", ".ts-seg.period button", (e) => {
			this.filters.period = $(e.currentTarget).attr("data-v");
			this.filters.from_date = ""; this.filters.to_date = "";
			this.load();
		});
		$w.on("click", ".ts-seg.status button", (e) => { this.filters.status = $(e.currentTarget).attr("data-v"); this.load(); });
		$w.on("click", ".ts-date", () => this.pickDates());
		$w.on("click", ".ts-group", () => this.pickGroups());
		$w.on("click", ".ts-process", () => this.pickProcesses());
		$w.on("click", ".ts-reset", () => { this.filters = this.defaults(); this.expanded.clear(); $w.find(".ts-text").val(""); this.load(); });
		$w.on("click", ".ts-stage", (e) => {
			const s = $(e.currentTarget).attr("data-stage");
			const cur = this.filters.stages;
			this.filters.stages = cur.length === 1 && cur[0] === s ? [] : [s];
			this.load();
		});
		$w.on("click", ".ts-rank-row", (e) => {
			const g = $(e.currentTarget).attr("data-group"), s = $(e.currentTarget).attr("data-stage");
			const same = this.filters.work_groups.length === 1 && this.filters.work_groups[0] === g && this.filters.stages.join() === s;
			this.filters.work_groups = same ? [] : [g];
			this.filters.stages = same ? [] : [s];
			this.load();
		});
		$w.on("click", ".ts-chip[data-preset]", (e) => {
			this.filters.dims = TS_PRESETS[+$(e.currentTarget).attr("data-preset")].slice();
			this.expanded.clear();
			this.load();
		});
		$w.on("click", ".ts-chip.custom", () => this.pickDims());
		$w.on("click", ".ts-expand", () => { this.walk((n) => { if (n.children.length || (n.days || []).length) this.expanded.add(this.nodeId(n)); }); this.paintTable(); });
		$w.on("click", ".ts-collapse", () => { this.expanded.clear(); this.paintTable(); });
		$w.on("click", "tr.node", (e) => {
			const id = $(e.currentTarget).attr("data-id");
			const node = this.index[id];
			if (!node) return;
			if (node.children.length || (node.days || []).length) {
				if (this.expanded.has(id)) this.expanded.delete(id); else this.expanded.add(id);
				this.paintTable();
			} else {
				this.openDetail(node);
			}
		});
		$w.on("click", "tr.day", (e) => {
			const node = this.index[$(e.currentTarget).attr("data-parent")];
			if (node) this.openDetail(node, $(e.currentTarget).attr("data-day"));
		});
		$w.on("click", "tfoot tr", () => this.openDetail(null));
	}

	nodeId(n) {
		return JSON.stringify(n.path);
	}

	walk(fn, nodes) {
		(nodes || (this.data && this.data.tree) || []).forEach((n) => { fn(n); this.walk(fn, n.children); });
	}

	async load() {
		this.paintFilters();
		const req = ++this.seq;
		try {
			const data = await frappe.xcall(TS_API + "get_stats", { filters: this.filters });
			if (req !== this.seq) return;
			this.data = data;
			this.filters.dims = data.filters.dims;
			this.paint();
		} catch (e) {
			if (req === this.seq) this.$w.find(".ts-table-wrap").html(`<div class="ts-empty">${__("加载失败，请刷新重试")}</div>`);
		}
	}

	paintFilters() {
		const f = this.filters, $w = this.$w;
		const range = this.data && this.data.filters && this.data.filters.period === f.period ? this.data.filters : f;
		$w.find(".ts-seg.mode button").each(function () { $(this).toggleClass("active", $(this).attr("data-v") === f.mode); });
		const custom = !f.period && (f.from_date || f.to_date);
		$w.find(".ts-seg.period button").each(function () { $(this).toggleClass("active", !custom && $(this).attr("data-v") === f.period); });
		$w.find(".ts-seg.status").toggle(f.mode === "batch");
		$w.find(".ts-seg.status button").each(function () { $(this).toggleClass("active", $(this).attr("data-v") === f.status); });
		const a = f.from_date, b = f.to_date;
		$w.find(".ts-date").attr("aria-pressed", String(!!custom))
			.text(custom ? (a === b ? a.slice(5) : (a ? a.slice(5) : "…") + " ~ " + (b ? b.slice(5) : "…")) : __("自选日期"));
		$w.find(".ts-group").attr("aria-pressed", String(!!f.work_groups.length))
			.text(f.work_groups.length ? __("组别") + "：" + f.work_groups.join("、") : __("组别"));
		$w.find(".ts-process").attr("aria-pressed", String(!!f.processes.length))
			.text(f.processes.length ? __("工序") + "：" + f.processes.join("、") : __("工序"));
		let when = __("全部日期");
		if (range.from_date || range.to_date) when = (range.from_date || "…") + " ~ " + (range.to_date || "…");
		const receiver = this.data && this.data.receiver;
		const hint = f.mode === "flow"
			? __("按发生日期：{0} 内实际发生的数量。发出含别的组别转入；期间增欠 = 发出 − 转出 − 收回。", [`<b>${ts_esc(when)}</b>`])
			: __("按外发批次：{0} 发出的外发单，现在的状态。发 = 外发 − 转给别的组别，发 = 收 + 欠；在途 = 还没签收。", [`<b>${ts_esc(when)}</b>`]);
		const who = receiver ? `<b>${__("分厂")}：${ts_esc((this.data.factories || []).join("、") || __("未登记"))}</b>　` : "";
		$w.find(".ts-hint").html(who + hint + "　" + __("点 ▸ 展开，款号 / 工序下面按日期列出每次外发；点日期行看外发单。"));
	}

	paint() {
		this.paintFilters();
		this.paintKpis();
		this.paintStages();
		this.paintRank();
		this.paintDims();
		this.paintTable();
	}

	label(measure) {
		const col = (this.data.columns || []).find((c) => c[0] === measure);
		return col ? col[1] : measure;
	}

	paintKpis() {
		const t = this.data.totals, flow = this.data.filters.mode === "flow";
		const tiles = flow
			? [["count", ""], ["sent", ""], ["transferred", ""], ["received", "good"], ["delta", t.delta > 0 ? "owed" : "good"]]
			: [["count", ""], ["sent", ""], ["transit", ""], ["received", "good"], ["owed", t.owed > 0 ? "owed" : "good"], ["rate", ""]];
		this.$w.find(".ts-kpis").css("grid-template-columns", window.innerWidth <= 1100 ? "" : `repeat(${tiles.length}, minmax(0, 1fr))`)
			.html(tiles.map(([m, cls]) => {
				let v = m === "rate" ? (t.rate == null ? "-" : t.rate + "%") : ts_num(t[m]);
				if (m === "delta" && t.delta > 0) v = "+" + v;
				return `<div class="ts-kpi ${cls}"><label>${ts_esc(this.label(m).replace("%", ""))}</label><b>${v}</b></div>`;
			}).join(""));
	}

	paintStages() {
		const flow = this.data.filters.mode === "flow", picked = this.data.filters.stages;
		// 分厂收货员只显示自己有组别的类别
		const opts = this.data.group_options || {};
		const stages = this.data.receiver ? this.data.stages.filter((s) => (opts[s.stage] || []).length) : this.data.stages;
		this.$w.find(".ts-stages").css("grid-template-columns", `repeat(${Math.max(stages.length, 1)}, minmax(0, 1fr))`).html(stages.map((s) => {
			const nums = flow
				? [[this.label("sent"), s.sent], [this.label("received"), s.received], [this.label("delta"), s.delta]]
				: [[this.label("sent"), s.sent], [this.label("received"), s.received], [this.label("owed"), s.owed]];
			const pct = s.sent > 0 ? Math.min(100, Math.round((s.received / s.sent) * 100)) : 0;
			const cls = picked.length ? (picked.includes(s.stage) ? "on" : "dim") : "";
			return `<button type="button" class="ts-stage ${TS_STAGE_CLASS[s.stage]} ${cls}" data-stage="${ts_esc(s.stage)}">
				<div class="ts-stage-top"><b>${ts_esc(s.stage)}</b><span>${s.count} ${__("单")}</span></div>
				<div class="ts-stage-nums">${nums.map(([l, v]) => `<div><label>${ts_esc(l)}</label><b>${ts_num(v)}</b></div>`).join("")}</div>
				<div class="ts-stage-bar"><span style="width:${pct}%"></span></div></button>`;
		}).join(""));
	}

	paintRank() {
		const flow = this.data.filters.mode === "flow", rows = this.data.top_groups || [];
		const receiver = this.data.receiver;
		this.$w.find(".ts-rank-title").html(flow
			? __("发出最多的组别") + `<small>${ts_esc(this.label("sent"))}</small>`
			: (receiver ? __("还欠最多的组别") : __("欠数最多的组别")) + `<small>${__("点组别只看它")}</small>`);
		const max = rows.reduce((a, r) => Math.max(a, r.value), 0) || 1;
		this.$w.find(".ts-rank").toggleClass("flow", flow).html(rows.length ? rows.map((r) => `
			<button type="button" class="ts-rank-row" data-group="${ts_esc(r.work_group)}" data-stage="${ts_esc(r.stage)}" title="${ts_esc(r.stage + " " + r.work_group + "：" + this.label(flow ? "sent" : "owed") + " " + r.value)}">
				<span class="ts-rank-name">${ts_esc(r.work_group)}<small>${ts_esc(r.stage)}</small></span>
				<span class="ts-rank-track"><span style="width:${Math.max(2, Math.round((r.value / max) * 100))}%"></span></span>
				<span class="ts-rank-val">${ts_num(r.value)}</span>
			</button>`).join("") : `<div class="ts-empty">${flow ? __("这段时间没有发出") : __("没有欠数")}</div>`);
	}

	paintDims() {
		const cur = this.filters.dims.join(",");
		const presetIdx = TS_PRESETS.findIndex((p) => p.join(",") === cur);
		const chips = TS_PRESETS.map((p, i) => `<button type="button" class="ts-chip ${i === presetIdx ? "active" : ""}" data-preset="${i}">${p.map((d) => __(TS_DIM_LABEL[d])).join(" › ")}</button>`);
		const customLabel = presetIdx < 0 ? this.filters.dims.map((d) => __(TS_DIM_LABEL[d])).join(" › ") : __("自定义…");
		chips.push(`<button type="button" class="ts-chip custom ${presetIdx < 0 ? "active" : ""}">${ts_esc(customLabel)}</button>`);
		this.$w.find(".ts-dims").html(`<span>${__("汇总")}</span>` + chips.join(""));
	}

	paintTable() {
		if (!this.data) return;
		const cols = this.data.columns, dims = this.data.filters.dims;
		this.index = {};
		const head = `<tr><th class="l">${dims.map((d) => __(TS_DIM_LABEL[d])).join(" / ")}</th>${cols.map(([m, h]) => `<th class="${TS_OPTIONAL[m] ? "opt" : ""}">${ts_esc(h)}</th>`).join("")}</tr>`;
		const rows = [];
		const add = (nodes, depth) => {
			nodes.forEach((n) => {
				const id = this.nodeId(n);
				this.index[id] = n;
				const open = this.expanded.has(id);
				const days = n.days || [];
				const kids = n.children.length || days.length;
				const caret = kids ? (open ? "▾" : "▸") : "";
				const sub = n.children.length ? `<span class="ts-more">(${n.children.length})</span>`
					: days.length ? `<span class="ts-more">(${days.length} ${__("天")})</span>` : "";
				rows.push(`<tr class="node d${depth}" data-id="${ts_esc(id)}"><td class="l"><span class="ts-caret">${caret}</span><small>${__(TS_DIM_LABEL[n.dim])}</small>${ts_esc(n.label)}${sub}</td>${this.cells(n.totals, cols)}</tr>`);
				if (open && n.children.length) add(n.children, depth + 1);
				if (open && !n.children.length) {
					days.forEach((d) => {
						const times = d.count > 1 ? `<span class="ts-day-n">${d.count} ${__("次")}</span>` : "";
						rows.push(`<tr class="day dd${depth}" data-parent="${ts_esc(id)}" data-day="${ts_esc(d.day)}"><td class="l">${this.dayChip(d.day)}${times}</td>${this.cells(d, cols)}</tr>`);
					});
				}
			});
		};
		add(this.data.tree, 0);
		this.paintLegend();
		const $wrap = this.$w.find(".ts-table-wrap");
		if (!rows.length) {
			$wrap.html(`<div class="ts-empty">${__("没有符合条件的数据")}</div>`);
			return;
		}
		$wrap.html(`<table class="ts-table"><thead>${head}</thead><tbody>${rows.join("")}</tbody>
			<tfoot><tr class="node"><td class="l">${__("合计")}</td>${this.cells(this.data.totals, cols)}</tr></tfoot></table>`);
	}

	dayColor(day) {
		const list = (this.data && this.data.days) || [];
		const i = list.indexOf(day);
		if (i < 0) return { bg: "#f1f5f9", fg: "#334155" };
		const step = list.length <= 1 ? TS_DAY_RAMP.length - 1 : Math.round((i / (list.length - 1)) * (TS_DAY_RAMP.length - 1));
		return { bg: TS_DAY_RAMP[step], fg: step >= 4 ? "#fff" : "#0c4a6e" };
	}

	dayChip(day) {
		if (!day) return `<span class="ts-day" style="background:#f1f5f9">${__("（空）")}</span>`;
		const c = this.dayColor(day);
		const wd = TS_WEEKDAY[new Date(day + "T00:00:00").getDay()];
		return `<span class="ts-day" style="background:${c.bg};color:${c.fg}" title="${ts_esc(day)}">${ts_esc(day.slice(5))} ${__("周")}${wd}</span>`;
	}

	paintLegend() {
		const days = (this.data && this.data.days) || [];
		const hasDays = (this.data.tree || []).length && !this.data.filters.dims.includes("day");
		this.$w.find(".ts-legend").html(hasDays && days.length > 1
			? __("日期颜色") + " " + __("旧") + TS_DAY_RAMP.map((c) => `<i style="background:${c}"></i>`).join("") + __("新") : "");
	}

	cells(t, cols) {
		return cols.map(([m]) => {
			const v = t[m];
			let cls = TS_OPTIONAL[m] ? "opt" : "";
			let text = ts_num(v);
			if (m === "rate") text = v == null ? "-" : v + "%";
			if ((m === "owed" || m === "delta") && v > 0) cls += " owed";
			else if (m === "owed" && t.sent > 0) { cls += " ok"; text = "✓ 0"; }
			else if (!v && m !== "rate") cls += " zero";
			if (m === "delta" && v > 0) text = "+" + text;
			return `<td class="${cls}">${text}</td>`;
		}).join("");
	}

	async openDetail(node, day) {
		const path = node ? Object.assign({}, node.path, day != null ? { day } : {}) : {};
		const title = node ? Object.keys(path).map((d) => __(TS_DIM_LABEL[d]) + " " + (path[d] || "（空）")).join(" · ") : __("全部明细");
		const d = new frappe.ui.Dialog({ title, size: "extra-large", fields: [{ fieldtype: "HTML", fieldname: "body" }] });
		const $b = d.fields_dict.body.$wrapper.html(`<div class="ts-loading">${__("加载中…")}</div>`);
		d.show();
		d.$wrapper.on("hidden.bs.modal", () => d.$wrapper.remove());
		let res;
		try {
			res = await frappe.xcall(TS_API + "get_detail", { filters: this.filters, path });
		} catch (e) {
			$b.html(`<div class="ts-empty">${__("加载失败")}</div>`);
			return;
		}
		const flow = this.data.filters.mode === "flow";
		const link = (doctype, name) => res.receiver ? ts_esc(name) : `<a href="/desk/${frappe.router.slug(doctype)}/${encodeURIComponent(name)}" target="_blank">${ts_esc(name)}</a>`;
		const body = res.rows.map((r) => {
			const doctype = r.kind === "收回" ? "Transit Receipt" : "Transit Dispatch";
			let tag;
			if (flow) tag = `<span class="ts-tag ${r.kind === "收回" ? "ok" : r.kind === "转出" ? "out" : "in"}">${ts_esc(r.kind)}</span>`;
			else tag = r.sign_status ? `<span class="ts-tag ${r.sign_status === "已签收" ? "ok" : "go"}">${ts_esc(r.sign_status)}</span>` : "";
			const note = r.from_group && r.kind !== "转出" ? __("转自") + " " + r.from_group : r.to_group ? __("转给") + " " + r.to_group : "";
			const nums = flow
				? [r.sent, r.transferred, r.received].map((v) => `<td class="${v ? "" : "zero"}">${v ? ts_num(v) : "-"}</td>`).join("")
				: `<td>${ts_num(r.sent)}</td><td>${ts_num(r.received)}</td><td class="${r.owed > 0 ? "owed" : "ok"}">${r.owed > 0 ? ts_num(r.owed) : "✓ 0"}</td>`;
			return `<tr><td class="l">${tag} ${link(doctype, r.ref)}</td><td class="l">${ts_esc(String(r.time).slice(5, 16))}</td>
				<td class="l">${ts_esc(r.stage)} ${ts_esc(r.work_group)}</td><td class="l">${ts_esc(r.style)}</td><td class="l">${ts_esc(r.work_process)}</td>
				${nums}<td class="l opt">${ts_esc(note)}</td></tr>`;
		}).join("");
		const numHead = flow
			? `<th>${ts_esc(this.label("sent"))}</th><th>${ts_esc(this.label("transferred"))}</th><th>${ts_esc(this.label("received"))}</th>`
			: `<th>${ts_esc(this.label("sent"))}</th><th>${ts_esc(this.label("received"))}</th><th>${ts_esc(this.label("owed"))}</th>`;
		$b.html(res.rows.length ? `<div class="ts-detail"><table class="ts-table"><thead><tr><th class="l">${__("单号")}</th><th class="l">${__("时间")}</th>
			<th class="l">${__("组别")}</th><th class="l">${__("款号")}</th><th class="l">${__("工序")}</th>${numHead}<th class="l opt">${__("说明")}</th></tr></thead>
			<tbody>${body}</tbody></table></div>
			${res.total > res.rows.length ? `<div class="ts-hint" style="margin-top:8px">${__("只显示最近 {0} 条，共 {1} 条；完整明细请导出 Excel", [res.rows.length, res.total])}</div>` : ""}`
			: `<div class="ts-empty">${__("没有明细")}</div>`);
	}

	pickGroups() {
		const chosen = new Set(this.filters.work_groups);
		const opts = (this.data && this.data.group_options) || {};
		const d = new frappe.ui.Dialog({ title: __("按组别筛选（可多选）"), fields: [{ fieldtype: "HTML", fieldname: "body" }] });
		const $b = d.fields_dict.body.$wrapper;
		const seen = new Set();
		TS_STAGES.forEach((stage) => {
			// 缝盘 / 后整组别一样，只列一次
			const groups = (opts[stage] || []).filter((g) => !seen.has(g));
			groups.forEach((g) => seen.add(g));
			if (!groups.length) return;
			$b.append($('<div class="ts-pick-stage"></div>').text(stage === "织机" ? __("织机组别") : stage === "缝盘" ? __("缝盘 / 后整组别") : __("后整组别")));
			const $grid = $('<div class="ts-pick-grid"></div>').appendTo($b);
			groups.forEach((g) => {
				const $btn = $('<button type="button" class="btn"></button>').text(g).addClass(chosen.has(g) ? "btn-primary" : "btn-default").appendTo($grid);
				$btn.on("click", () => {
					if (chosen.has(g)) chosen.delete(g); else chosen.add(g);
					$btn.toggleClass("btn-primary", chosen.has(g)).toggleClass("btn-default", !chosen.has(g));
				});
			});
		});
		if (!seen.size) $b.html(`<div class="ts-empty">${__("没有可选的组别")}</div>`);
		d.set_primary_action(__("确定"), () => { d.hide(); this.filters.work_groups = Array.from(chosen); this.load(); });
		d.set_secondary_action_label(__("清空"));
		d.set_secondary_action(() => { d.hide(); this.filters.work_groups = []; this.load(); });
		d.show();
	}

	pickProcesses() {
		const chosen = new Set(this.filters.processes);
		const list = (this.data && this.data.processes) || [];
		const d = new frappe.ui.Dialog({ title: __("按工序筛选（可多选）"), fields: [{ fieldtype: "HTML", fieldname: "body" }] });
		const $grid = $('<div class="ts-pick-grid" style="grid-template-columns:repeat(auto-fill,minmax(120px,1fr))"></div>').appendTo(d.fields_dict.body.$wrapper);
		list.forEach((p) => {
			const $btn = $('<button type="button" class="btn"></button>').text(p).addClass(chosen.has(p) ? "btn-primary" : "btn-default").appendTo($grid);
			$btn.on("click", () => {
				if (chosen.has(p)) chosen.delete(p); else chosen.add(p);
				$btn.toggleClass("btn-primary", chosen.has(p)).toggleClass("btn-default", !chosen.has(p));
			});
		});
		d.set_primary_action(__("确定"), () => { d.hide(); this.filters.processes = Array.from(chosen); this.load(); });
		d.set_secondary_action_label(__("清空"));
		d.set_secondary_action(() => { d.hide(); this.filters.processes = []; this.load(); });
		d.show();
	}

	pickDims() {
		const picked = this.filters.dims.slice();
		const d = new frappe.ui.Dialog({ title: __("按什么汇总（按点的顺序，最多 3 层）"), fields: [{ fieldtype: "HTML", fieldname: "body" }] });
		const $list = $('<div class="ts-dim-list"></div>').appendTo(d.fields_dict.body.$wrapper);
		const paint = () => {
			$list.empty();
			((this.data && this.data.dimensions) || []).forEach((dim) => {
				const i = picked.indexOf(dim.key);
				$(`<button type="button"><i>${i >= 0 ? i + 1 : ""}</i>${ts_esc(__(dim.label))}</button>`).toggleClass("on", i >= 0)
					.on("click", () => {
						if (i >= 0) picked.splice(i, 1);
						else if (picked.length < 3) picked.push(dim.key);
						paint();
					}).appendTo($list);
			});
		};
		paint();
		d.set_primary_action(__("确定"), () => {
			if (!picked.length) { frappe.show_alert({ message: __("至少选一个"), indicator: "orange" }); return; }
			d.hide(); this.filters.dims = picked; this.expanded.clear(); this.load();
		});
		d.show();
	}

	pickDates() {
		const d = new frappe.ui.Dialog({
			title: this.filters.mode === "flow" ? __("按发生日期") : __("按发出日期"),
			fields: [
				{ fieldtype: "Date", fieldname: "from_date", label: __("从"), default: this.filters.from_date || "" },
				{ fieldtype: "Date", fieldname: "to_date", label: __("到"), default: this.filters.to_date || "" },
			],
			primary_action_label: __("确定"),
			primary_action: (v) => { d.hide(); this.filters.period = ""; this.filters.from_date = v.from_date || ""; this.filters.to_date = v.to_date || ""; this.load(); },
		});
		d.set_secondary_action_label(__("清空"));
		d.set_secondary_action(() => { d.hide(); this.filters.period = ""; this.filters.from_date = ""; this.filters.to_date = ""; this.load(); });
		d.show();
	}

	exportXlsx() {
		const url = "/api/method/" + TS_API + "export_stats?filters=" + encodeURIComponent(JSON.stringify(this.filters));
		window.open(url, "_blank");
	}
}
