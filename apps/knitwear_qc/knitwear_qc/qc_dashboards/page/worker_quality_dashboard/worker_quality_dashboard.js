/* QA Quality Dashboard — realtime, Desk Page /app/worker-quality-dashboard */
(function () {
	if (typeof frappe === "undefined") return;
	frappe.provide("frappe.pages");
	frappe.pages["worker-quality-dashboard"] = frappe.pages["worker-quality-dashboard"] || {};

	var chinese = /^zh(?:[-_]|$)/i.test(frappe.boot?.lang || document.documentElement.lang);
	var label = (zh, en) => chinese ? zh : en;
	// Titles/headings/column labels: Chinese, then English on its own line.
	var bi = (zh, en) => esc(zh) + '<span class="wqd-en">' + esc(en) + "</span>";
	// Mobile card labels come from data-label (CSS ::before, white-space:pre-line).
	var biAttr = (zh, en) => esc(zh) + "&#10;" + esc(en);
	// 疵点率/疵品率: ≤ 8% green, above stays red (compare the value as displayed).
	var RATE_LIMIT = 8;
	var rateBad = rate => Number((rate || 0).toFixed(2)) > RATE_LIMIT;
	var rateColor = rate => rateBad(rate) ? "#c0392b" : "#1e8449";
	function stageLabel(value) {
		var match = /^([\p{Script=Han}]+) ([A-Za-z][A-Za-z -]*)$/u.exec(value);
		return match ? label(match[1], match[2]) : value;
	}

	var EVENT = "qc_dashboard_update";
	var FALLBACK_MS = 60000;
	// 实时连接正常时不再每分钟重算，只每 10 分钟兜底一次（防漏推送）；页面在后台时都不刷新，回前台补一次
	var LIVE_SAFETY_MS = 10 * 60000;
	var DEBOUNCE_MS = 400;
	var WORK_GROUP_ROWS = [
		["A", "S", "C", "2", "3"],
		["1", "4", "6", "9", "11"],
		["12", "13", "16", "18", "19", "21"],
		["8", "10", "15", "20"],
		["YX", "SX", "JY", "XT", "SF"],
		["SYM", "FX", "YDJ", "YDC", "JN"],
		["JH", "LF", "GL", "GT", "YF"],
		["XY", "DFHD", "FQ", "JYF", "HX"],
		["HT", "HS", "XR", "BL", "ZCZ"]
	];

	var CSS = `
.wqd-wrap { padding: 12px 4px 30px; }
.wqd-en { display:block; font-size:.85em; font-weight:inherit; opacity:.8; line-height:1.25; letter-spacing:0; text-transform:none; }
.wqd-quick .btn .wqd-en { font-size:11px; }
.page-head .es-breadcrumbs__label.wqd-title { display:block; white-space:normal; line-height:1.2; }
.page-head .es-breadcrumbs__label.wqd-title .wqd-en { font-size:12px; font-weight:500; color:#687580; margin-top:1px; }
.modal-title .wqd-en { font-size:13px; font-weight:600; margin-top:2px; }
.wqd-table th .wqd-en { font-size:10.5px; font-weight:500; margin-top:1px; }
.wqd-card h4 .wqd-en { font-size:11.5px; font-weight:500; color:#80868b; margin-top:2px; }
.wqd-foot .wqd-en { font-size:inherit; }
.wqd-top { display:grid; grid-template-columns:minmax(0,1fr) auto; gap:10px; align-items:center; margin-bottom:14px; }
.wqd-status { display:inline-flex; align-items:center; gap:6px; font-size:12px; color:#555; padding:5px 10px; border-radius:14px; background:#f4f5f7; }
.wqd-status-group { display:flex; flex-direction:column; align-items:flex-start; gap:4px; }
.wqd-updated { font-size:11.5px; color:#687580; overflow-wrap:anywhere; }
.wqd-dot { width:9px; height:9px; border-radius:50%; background:#c0392b; }
.wqd-dot.on { background:#1e8449; }
.wqd-dot.polling { background:#b9770e; }
.wqd-quick, .wqd-details { grid-column:1 / -1; display:flex; flex-wrap:wrap; gap:8px; }
.wqd-quick .btn { min-height:36px; padding:4px 10px; }
.wqd-quick .btn[aria-pressed="true"] { color:#125ba5; background:#e8f3fe; }
.wqd-quick .wqd-clear:disabled { opacity:.45; }
.wqd-picker-hint { margin:-4px 0 10px; font-size:12px; color:#687580; }
.wqd-selection:empty { display:none; }
.wqd-selection { font-size:12px; color:#687580; margin:-5px 0 12px; overflow-wrap:anywhere; }
.wqd-options { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:8px; max-height:60vh; overflow-y:auto; }
.wqd-options .btn { min-width:0; min-height:44px; white-space:normal; overflow-wrap:anywhere; text-align:start; }
.wqd-options small { display:block; font-size:11px; line-height:1.25; }
.wqd-picker-range { margin:0 0 10px; font-size:12px; color:#687580; }
.wqd-group-grid { display:flex; flex-direction:column; }
.wqd-group-row { display:grid; gap:6px; }
.wqd-group-row .btn { padding:3px 2px; text-align:center; }
.wqd-group-row small { font-size:10px; }
.wqd-group-note { border-top:1px dashed #cbd5e1; padding-top:6px; color:#64748b; font-size:12px; }
.wqd-kpis { display:grid; grid-template-columns:repeat(6, minmax(0,1fr)); gap:12px; margin-bottom:16px; }
.wqd-kpi { background:#fff; border:1px solid #e6e8ec; border-radius:10px; padding:14px 16px; min-width:0; }
.wqd-kpi .k { font-size:12px; color:#8a8f98; letter-spacing:.4px; line-height:1.3; overflow-wrap:anywhere; }
.wqd-kpi .k span, .wqd-kpi .s span { display:block; }
.wqd-kpi .k .en { font-size:10.5px; letter-spacing:.6px; color:#a9afb8; margin-top:1px; }
.wqd-kpi .v { font-size:30px; font-weight:700; line-height:1.15; margin-top:4px; }
.wqd-kpi .s { font-size:12px; color:#9aa0a6; line-height:1.35; margin-top:2px; overflow-wrap:anywhere; }
.wqd-kpi .s .en { font-size:11px; color:#a9afb8; margin-top:1px; }
.wqd-kpi.bad .v { color:#c0392b; }
.wqd-kpi.good .v { color:#1e8449; }
.wqd-grid { display:grid; grid-template-columns: minmax(0, 2.2fr) minmax(0, 1fr); gap:14px; }
.wqd-card { background:#fff; border:1px solid #e6e8ec; border-radius:10px; overflow:hidden; }
.wqd-card h4 { margin:0; padding:12px 16px; font-size:13px; font-weight:600; border-bottom:1px solid #eef0f3; color:#3c4043; }
.wqd-rows { overflow-x:auto; }
.wqd-table { width:100%; border-collapse:collapse; font-size:13px; }
.wqd-table th { text-align:left; font-size:11.5px; color:#8a8f98; font-weight:600; padding:9px 10px; background:#fafbfc; border-bottom:1px solid #eef0f3; white-space:nowrap; vertical-align:bottom; line-height:1.3; }
.wqd-table td { padding:9px 10px; border-bottom:1px solid #f3f4f6; vertical-align:middle; }
.wqd-table tr:last-child td { border-bottom:none; }
.wqd-rank { font-weight:700; color:#9aa0a6; }
@media (min-width: 768px) {
 .wqd-table .wqd-th-style, .wqd-table .wqd-style { max-width:120px; }
 .wqd-table .wqd-th-customer, .wqd-table .wqd-customer { min-width:96px; max-width:120px; }
 .wqd-table .wqd-th-group, .wqd-table .wqd-group { width:52px; text-align:center; white-space:nowrap; }
 .wqd-table .wqd-th-drate, .wqd-table .wqd-drate { width:105px; min-width:90px; white-space:nowrap; }
}
.wqd-style { font-weight:600; color:#1f272e; }
.wqd-customer { color:#475569; }
.wqd-qc { font-weight:600; }
.wqd-rate { font-weight:700; }
.wqd-bar { height:6px; border-radius:3px; background:#f0f2f5; margin-top:5px; overflow:hidden; }
.wqd-bar i { display:block; height:100%; border-radius:3px; background:#c0392b; }
.wqd-defect { display:flex; align-items:flex-start; gap:10px; padding:10px 16px; border-bottom:1px solid #f3f4f6; font-size:13px; }
.wqd-defect:last-child { border-bottom:none; }
.wqd-defect .n { flex:1 1 auto; min-width:0; white-space:normal; overflow-wrap:anywhere; line-height:1.4; }
.wqd-defect .n > span { display:block; }
.wqd-defect .l1 { font-weight:600; color:#1f272e; }
.wqd-defect .l2, .wqd-defect .l3 { font-size:12px; color:#687580; }
.wqd-defect .c { font-variant-numeric:tabular-nums; font-weight:700; }
.wqd-defect .b { width:70px; height:6px; background:#f0f2f5; border-radius:3px; overflow:hidden; }
.wqd-defect .b i { display:block; height:100%; background:#b9770e; }
.wqd-empty { padding:26px 16px; text-align:center; color:#9aa0a6; font-size:13px; }
.wqd-foot { margin-top:10px; font-size:11.5px; color:#9aa0a6; display:flex; gap:14px; flex-wrap:wrap; }
body.wqd-fullscreen .wqd-wrap { background:#fff; padding:18px; }
@media (max-width: 1100px) { .wqd-grid { grid-template-columns:1fr; } .wqd-kpis { grid-template-columns:repeat(2, minmax(0,1fr)); } }
.wqd-wrap .wqd-filter { display:flex; flex-direction:column; gap:4px; margin:0; font-weight:400; }
.wqd-wrap .wqd-filter > span { font-size:11px; color:#687580; }
.wqd-wrap .wqd-filter .form-control { width:150px; }
.wqd-wrap .wqd-filter-stage .form-control { width:170px; }
.wqd-actions { display:flex; gap:8px; }
.wqd-actions .btn { width:30px; height:30px; padding:0; display:inline-flex; align-items:center; justify-content:center; }
.wqd-actions .wqd-ico { width:16px; height:16px; display:block; }
@media (max-width: 767px) {
 .wqd-wrap { min-width:0; padding:10px 0 max(28px, env(safe-area-inset-bottom)); }
 .wqd-quick, .wqd-details { display:grid; min-width:0; }
 .wqd-quick { grid-template-columns:repeat(4,minmax(0,1fr)); }
 .wqd-details { grid-template-columns:repeat(2,minmax(0,1fr)); }
 .wqd-details .wqd-filter-stage { grid-column:1 / -1; }
 .wqd-quick .btn { min-width:0; min-height:42px; padding:4px; white-space:normal; line-height:1.2; text-align:center; }
 .wqd-wrap .wqd-filter { min-width:0; }
 .wqd-wrap .wqd-filter .form-control { width:100%; min-width:0; max-width:100%; height:44px; }
 .wqd-wrap .wqd-actions .btn { width:40px; height:40px; }
 .wqd-wrap .wqd-kpis { gap:10px; }
 .wqd-wrap .wqd-kpi { min-width:0; padding:12px; }
 .wqd-wrap .wqd-kpi .k, .wqd-wrap .wqd-kpi .s { letter-spacing:0; overflow-wrap:anywhere; line-height:1.5; }
 .wqd-wrap .wqd-kpi .v { font-size:clamp(22px,6.6vw,28px); overflow-wrap:anywhere; font-variant-numeric:tabular-nums; }
 .wqd-wrap .wqd-grid, .wqd-wrap .wqd-card, .wqd-wrap .wqd-rows { min-width:0; }
 .wqd-wrap .wqd-rows { overflow-x:visible; }
 .wqd-wrap .wqd-card h4 { padding:12px; line-height:1.5; }
 .wqd-wrap .wqd-table, .wqd-wrap .wqd-table tbody { display:block; width:100%; }
 .wqd-wrap .wqd-table thead { display:none; }
 .wqd-wrap .wqd-table tbody tr { position:relative; display:grid; grid-template-columns:repeat(12,minmax(0,1fr)); gap:12px 8px; padding:14px 12px; border-bottom:1px solid #eef0f3; }
 .wqd-wrap .wqd-table tbody tr:last-child { border-bottom:0; }
 .wqd-wrap .wqd-table td { display:block; min-width:0; padding:0; border:0; overflow-wrap:anywhere; font-variant-numeric:tabular-nums; }
 .wqd-wrap .wqd-table .wqd-rank { position:absolute; top:14px; left:12px; width:24px; line-height:22px; color:#89949d; }
 /* card: style / 疵点率 + 疵品率 side by side / 客人 组别 QC / 样本 疵点数 疵品数 单据 */
 .wqd-wrap .wqd-table .wqd-style { grid-row:1; grid-column:1 / -1; padding-left:30px; align-self:center; line-height:22px; }
 .wqd-wrap .wqd-table .wqd-rate-cell { grid-row:2; grid-column:1 / 7; }
 .wqd-wrap .wqd-table .wqd-drate { grid-row:2; grid-column:7 / 13; }
 .wqd-wrap .wqd-table .wqd-rate-cell, .wqd-wrap .wqd-table .wqd-drate { padding:8px 10px; border-radius:8px; background:#f7f8fa; }
 .wqd-wrap .wqd-table .wqd-rate-cell .wqd-rate, .wqd-wrap .wqd-table .wqd-drate .wqd-rate { font-size:18px; line-height:1.3; }
 .wqd-wrap .wqd-table .wqd-rate-cell .wqd-bar, .wqd-wrap .wqd-table .wqd-drate .wqd-bar { max-width:none; margin:6px 0 0; }
 .wqd-wrap .wqd-table .wqd-customer { grid-row:3; grid-column:1 / 5; }
 .wqd-wrap .wqd-table .wqd-group { grid-row:3; grid-column:5 / 9; }
 .wqd-wrap .wqd-table .wqd-qc { grid-row:3; grid-column:9 / 13; }
 .wqd-wrap .wqd-table td:nth-child(5) { grid-row:4; grid-column:1 / 4; }
 .wqd-wrap .wqd-table td:nth-child(6) { grid-row:4; grid-column:4 / 7; }
 .wqd-wrap .wqd-table td:nth-child(8) { grid-row:4; grid-column:7 / 10; }
 .wqd-wrap .wqd-table td:nth-child(11) { grid-row:4; grid-column:10 / 13; }
 .wqd-wrap .wqd-table td[data-label] { text-align:left !important; }
 .wqd-wrap .wqd-table td[data-label]::before { content:attr(data-label); display:block; white-space:pre-line; color:#687580; font-size:11px; font-weight:400; line-height:1.35; margin-bottom:3px; }
 .wqd-wrap .wqd-defect { display:grid; grid-template-columns:44px minmax(0,1fr); gap:5px 10px; padding:12px; }
 .wqd-wrap .wqd-defect .c { grid-column:1; grid-row:1; align-self:start; }
 .wqd-wrap .wqd-defect .n { grid-column:2; grid-row:1 / 3; white-space:normal; overflow:visible; text-overflow:clip; overflow-wrap:anywhere; line-height:1.6; }
 .wqd-wrap .wqd-defect .b { grid-column:1; grid-row:2; width:44px; align-self:start; }
 .wqd-wrap .wqd-foot { gap:5px; line-height:1.6; overflow-wrap:anywhere; }
 .wqd-wrap .wqd-foot > span { width:100%; }
 body.wqd-fullscreen .wqd-wrap { padding:12px; }
}
`;

	function fmt(n) {
		return (n === null || n === undefined) ? "-" : Number(n).toLocaleString("en-US");
	}

	function esc(s) {
		return frappe.utils.escape_html(s == null ? "" : String(s));
	}

	function WorkerQualityDashboard(wrapper, page) {
		this.wrapper = wrapper;
		this.page = page;
		this.seq = 0;
		this.pickerSeq = 0;
		this.timer = null;
		this.debounceTimer = null;
		this.destroyed = false;
		this.filters = this.defaultFilters();
		// Inspectors picked per button; filters.inspector is their union.
		this.inspectorPicks = { qa: [], production: [] };
		this.inspectorWhole = { qa: false, production: false };
		this.build();
		this.bind();
		this.subscribe();
		this.load();
		this.timer = setInterval(() => this.tick(), FALLBACK_MS);
	}

	WorkerQualityDashboard.prototype.isLive = function () {
		return !!frappe.realtime.socket?.connected && !this.refreshFailed;
	};

	// Called every FALLBACK_MS: poll only when there is no live connection (or as a rare safety net).
	WorkerQualityDashboard.prototype.tick = function () {
		if (this.destroyed) return;
		if (document.hidden) {
			this.stale = true;
			return;
		}
		var age = Date.now() - (this.loadedAt || 0);
		if (!this.isLive() || age >= LIVE_SAFETY_MS) this.load();
	};

	WorkerQualityDashboard.prototype.defaultFilters = function () {
		var today = frappe.datetime.get_today();
		return { from_date: frappe.datetime.add_days(today, -6), to_date: today, period: "", stage: "", workshop: [], style: [], customer: [], inspector: [] };
	};

	WorkerQualityDashboard.prototype.hasFilters = function () {
		var f = this.filters, d = this.defaultFilters();
		return !!(f.period || f.stage || f.workshop.length || f.style.length || f.customer.length || f.inspector.length ||
			f.from_date !== d.from_date || f.to_date !== d.to_date);
	};

	WorkerQualityDashboard.prototype.clearFilters = function () {
		this.filters = this.defaultFilters();
		this.inspectorPicks = { qa: [], production: [] };
		this.inspectorWhole = { qa: false, production: false };
		$(this.wrapper).find(".page-content .wqd-stage").val("");
		this.syncFilters();
		this.load();
	};

	WorkerQualityDashboard.prototype.build = function () {
		var $w = $(this.wrapper).find(".page-content");
		$w.html(`
			<div class="wqd-wrap">
				<div class="wqd-top">
					<div class="wqd-status-group">
						<div class="wqd-updated">${label("最近更新", "Last updated")} —</div>
						<div class="wqd-status"><span class="wqd-dot"></span><span class="wqd-status-text">${label("正在加载…", "Loading…")}</span></div>
					</div>
					<div class="wqd-actions">
						<button type="button" class="btn btn-default btn-sm wqd-refresh" title="${label("刷新", "Refresh")}" aria-label="${label("刷新", "Refresh")}"><svg class="wqd-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/><path d="M8 16H3v5"/></svg></button>
						<button type="button" class="btn btn-default btn-sm wqd-full" title="${label("全屏", "Fullscreen")}" aria-label="${label("全屏", "Fullscreen")}"><svg class="wqd-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 3H5a2 2 0 0 0-2 2v3"/><path d="M21 8V5a2 2 0 0 0-2-2h-3"/><path d="M3 16v3a2 2 0 0 0 2 2h3"/><path d="M16 21h3a2 2 0 0 0 2-2v-3"/></svg></button>
					</div>
					<div class="wqd-quick" role="group" aria-label="${label("快捷筛选", "Quick filters")}">
						<button type="button" class="btn btn-default btn-sm" data-period="today" aria-pressed="false">${bi("今天", "Today")}</button>
						<button type="button" class="btn btn-default btn-sm" data-period="week" aria-pressed="false">${bi("本周", "This week")}</button>
						<button type="button" class="btn btn-default btn-sm wqd-pick-style" aria-pressed="false">${bi("款号", "Style")}</button>
						<button type="button" class="btn btn-default btn-sm wqd-pick-customer" aria-pressed="false">${bi("客户", "Customer")}</button>
						<button type="button" class="btn btn-default btn-sm" data-inspectors="qa" aria-pressed="false">${bi("QA组", "QA group")}</button>
						<button type="button" class="btn btn-default btn-sm" data-inspectors="production" aria-pressed="false">${bi("生产组", "Production group")}</button>
						<button type="button" class="btn btn-default btn-sm wqd-pick-workshop" aria-pressed="false">${bi("组别", "Work group")}</button>
						<button type="button" class="btn btn-default btn-sm wqd-clear" disabled>${bi("清空筛选", "Clear filters")}</button>
					</div>
					<div class="wqd-details">
						<label class="wqd-filter"><span>${bi("开始日期", "From")}</span><input type="date" class="form-control input-sm wqd-from"></label>
						<label class="wqd-filter"><span>${bi("结束日期", "To")}</span><input type="date" class="form-control input-sm wqd-to"></label>
						<label class="wqd-filter wqd-filter-stage"><span>${bi("验货阶段", "Inspection stage")}</span><select class="form-control input-sm wqd-stage"><option value="">${label("全部阶段", "All stages")}</option></select></label>
					</div>
				</div>
				<div class="wqd-selection" aria-live="polite"></div>

				<div class="wqd-kpis">
					<div class="wqd-kpi"><div class="k"><span>样本件数</span><span class="en">SAMPLES</span></div><div class="v wqd-t-sample">-</div><div class="s"><span>抽检样本</span><span class="en">Sampled pieces</span></div></div>
					<div class="wqd-kpi bad"><div class="k"><span>疵点数</span><span class="en">DEFECTS</span></div><div class="v wqd-t-defects">-</div><div class="s"><span>疵点数量合计</span><span class="en">Total defect points</span></div></div>
					<div class="wqd-kpi wqd-kpi-rate"><div class="k"><span>疵点率</span><span class="en">DEFECT RATE</span></div><div class="v wqd-t-rate">-</div><div class="s"><span>疵点数 ÷ 样本件数</span><span class="en">Defects ÷ Samples</span></div></div>
					<div class="wqd-kpi bad"><div class="k"><span>疵品数</span><span class="en">DEFECTIVE</span></div><div class="v wqd-t-defective">-</div><div class="s"><span>疵品件数合计</span><span class="en">Defective pieces</span></div></div>
					<div class="wqd-kpi wqd-kpi-drate"><div class="k"><span>疵品率</span><span class="en">DEFECTIVE RATE</span></div><div class="v wqd-t-defective-rate">-</div><div class="s"><span>疵品数 ÷ 样本件数</span><span class="en">Defective ÷ Samples</span></div></div>
					<div class="wqd-kpi good"><div class="k"><span>看板 QC 人数</span><span class="en">QC HEADCOUNT</span></div><div class="v wqd-t-qc">-</div><div class="s"><span>QC 人数 · 单据数</span><span class="en">QCs · Documents</span></div></div>
				</div>

				<div class="wqd-grid">
					<div class="wqd-card">
						<h4>${bi("不良率排名", "Ranking")}</h4>
						<div class="wqd-rows"></div>
					</div>
					<div class="wqd-card">
						<h4>${bi("主要疵点类型", "Top defects")}</h4>
						<div class="wqd-mix"></div>
					</div>
				</div>

				<div class="wqd-foot">
					<span class="wqd-rule">${bi("疵点率 = 疵点数 ÷ 样本件数 × 100% · 疵品率 = 疵品件数 ÷ 样本件数 × 100% · 8% 及以下绿色，高于 8% 红色", "Defect rate = Defects ÷ Samples × 100% · Defective rate = Defective ÷ Samples × 100% · ≤ 8% green, above 8% red")}</span>
				</div>
			</div>
		`);
		$("#wqd-css").remove();
		$("<style id='wqd-css'></style>").text(CSS).appendTo("head");
		$w.find(".wqd-from").val(this.filters.from_date);
		$w.find(".wqd-to").val(this.filters.to_date);

		frappe.xcall("knitwear_qc.api.get_filter_options").then((res) => {
			var $s = $w.find(".wqd-stage");
			(res.stages || []).forEach((v) => $s.append($("<option>").val(v).text(stageLabel(v))));
		}).catch(() => {});
	};

	WorkerQualityDashboard.prototype.pickFilter = async function (field, inspectorGroup) {
		var titles = {
			style: bi("按款号筛选", "Filter by style"),
			customer: bi("按客户筛选", "Filter by customer"),
			inspector: inspectorGroup === "qa" ? bi("QA组", "QA group") : bi("生产组", "Production group"),
			workshop: bi("选择组别", "Select work group")
		};
		var allLabels = {
			style: label("全部款号", "All styles"),
			customer: label("全部客户", "All customers"),
			inspector: inspectorGroup === "qa" ? label("全部QA组", "Whole QA group") : label("全部生产组", "Whole production group"),
			workshop: label("全部组别", "All work groups")
		};
		var dateArgs = { from_date: this.filters.from_date, to_date: this.filters.to_date, period: this.filters.period };
		var request = ++this.pickerSeq;
		var result, inspectors;
		try {
			[result, inspectors] = await Promise.all([
				frappe.xcall("knitwear_qc.api.get_dashboard_filter_counts", { kind: field, ...dateArgs }),
				inspectorGroup ? frappe.xcall("qc_inspector_counts") : []
			]);
		} catch {
			return; // Frappe displays the request error.
		}
		if (this.destroyed || request !== this.pickerSeq ||
			Object.entries(dateArgs).some(([key, value]) => this.filters[key] !== value)) return;

		var current = inspectorGroup ? this.inspectorPicks[inspectorGroup] : this.filters[field];
		var picked = new Set(current);
		var dlg = new frappe.ui.Dialog({
			title: titles[field],
			fields: [{ fieldname: "options", fieldtype: "HTML" }],
			primary_action_label: label("确定", "Apply"),
			primary_action: () => {
				var values = [...picked];
				if (inspectorGroup) {
					this.inspectorPicks[inspectorGroup] = values;
					this.inspectorWhole[inspectorGroup] = groupMembers.length > 0 && allPicked();
					this.filters.inspector = [...new Set(this.inspectorPicks.qa.concat(this.inspectorPicks.production))];
				} else {
					this.filters[field] = values;
				}
				dlg.hide();
				this.syncFilters();
				this.load();
			},
			secondary_action_label: label("取消", "Cancel"),
			secondary_action: () => dlg.hide()
		});
		var $body = dlg.fields_dict.options.$wrapper;
		var $range = $('<div class="wqd-picker-range"></div>').appendTo($body);
		$('<div class="wqd-picker-hint"></div>').text(label("可多选，选好后点“确定”。", "Pick one or more, then tap Apply.")).appendTo($body);
		var $options = $('<div class="wqd-options"></div>').appendTo($body);
		var count = n => fmt(n) + label(" 份报告", n === 1 ? " report" : " reports");
		var setPressed = ($btn, on) => $btn.toggleClass("btn-primary", on).toggleClass("btn-default", !on).attr("aria-pressed", String(on));
		var $all;
		var groupMembers = [];  // inspector dialogs: "全部QA组/全部生产组" picks every member
		var allPicked = () => groupMembers.length ? groupMembers.every(name => picked.has(name)) : picked.size === 0;
		var refresh = () => {
			setPressed($all, allPicked());
			$options.find("[data-value]").each((_, el) => setPressed($(el), picked.has(el.dataset.value)));
		};
		var add = (value, text, detail, $target = $options) => {
			var $option = $('<button type="button" class="btn"></button>').text(text)
				.on("click", () => {
					if (value === "" && groupMembers.length) {
						var all = allPicked();
						picked.clear();
						if (!all) groupMembers.forEach(name => picked.add(name));
					} else if (value === "") picked.clear();
					else if (picked.has(value)) picked.delete(value);
					else picked.add(value);
					refresh();
				}).appendTo($target);
			if (value !== "") $option.attr("data-value", value);
			$("<small></small>").text(detail).appendTo($option);
			return $option;
		};
		var range = [result.from_date, result.to_date].map(date => frappe.datetime.str_to_user(date)).join(label(" 至 ", " to "));
		$all = add("", allLabels[field], count(result.total));
		if (field === "style" || field === "customer") {
			var listed = new Set();
			result.rows.forEach((row) => {
				var detail = count(row.n);
				if (row.latest_report_date) detail += " · " + frappe.datetime.str_to_user(row.latest_report_date);
				listed.add(row.value);
				add(row.value, row.value, detail);
			});
			current.filter(value => !listed.has(value)).forEach(value => add(value, value, count(0)));
		} else if (field === "inspector") {
			var counts = new Map(result.rows.map(row => [row.value.trim().toLowerCase(), row.n]));
			var options = inspectors.filter(row => row.group === inspectorGroup).map(row => ({
				name: row.qc_inspector,
				n: counts.get(row.qc_inspector.trim().toLowerCase()) || 0
			}));
			options.sort((a, b) => b.n - a.n || a.name.localeCompare(b.name));
			var groupTotal = options.reduce((total, row) => total + row.n, 0);
			range += label(" · 本组 ", " · Group total: ") + count(groupTotal);
			groupMembers = options.map(row => row.name);
			$all.find("small").text(count(groupTotal));
			options.forEach(row => add(row.name, row.name, count(row.n)));
		} else {
			$options.addClass("wqd-group-grid");
			var counts = new Map(result.rows.map(row => [row.value, row.n]));
			var configured = new Set(WORK_GROUP_ROWS.flat());
			var extra = result.rows.filter(row => !configured.has(row.value)).map(row => row.value);
			var rows = WORK_GROUP_ROWS.concat(extra.length ? [extra] : []);
			rows.forEach(function (row, idx) {
				if (idx === 7 || idx === WORK_GROUP_ROWS.length) {
					$('<div class="wqd-group-note"></div>').html(idx === 7 ? bi("织机其余分组代号", "Other knitting groups") : bi("其他已有组别", "Other work groups")).appendTo($options);
				}
				var columns = idx === WORK_GROUP_ROWS.length ? Math.min(5, row.length) : row.length;
				var $row = $('<div class="wqd-group-row"></div>')
					.css("grid-template-columns", "repeat(" + columns + ",minmax(0,1fr))").appendTo($options);
				row.forEach(group => add(group, group, count(counts.get(group) || 0), $row));
			});
		}
		refresh();
		$range.text(range);
		this.filterDialog?.hide();
		this.filterDialog = dlg;
		dlg.$wrapper.one("hidden.bs.modal", () => {
			dlg.$wrapper.remove();
			if (this.filterDialog === dlg) this.filterDialog = null;
		});
		dlg.show();
	};

	WorkerQualityDashboard.prototype.syncFilters = function (dates = this.filters) {
		var $w = $(this.wrapper).find(".page-content");
		var f = this.filters;
		var list = values => values.join(label("、", ", "));
		var groupText = group => this.inspectorWhole[group] ? label("全部", "all") : list(this.inspectorPicks[group]);
		$w.find(".wqd-from").val(dates.from_date);
		$w.find(".wqd-to").val(dates.to_date);
		$w.find("[data-period]").each((_, el) => $(el).attr("aria-pressed", String(el.dataset.period === f.period)));
		$w.find("[data-inspectors]").each((_, el) => $(el).attr("aria-pressed", String(this.inspectorPicks[el.dataset.inspectors].length > 0)));
		$w.find(".wqd-pick-style").attr("aria-pressed", String(f.style.length > 0));
		$w.find(".wqd-pick-customer").attr("aria-pressed", String(f.customer.length > 0));
		$w.find(".wqd-pick-workshop").attr("aria-pressed", String(f.workshop.length > 0));
		$w.find(".wqd-clear").prop("disabled", !this.hasFilters());
		$w.find(".wqd-selection").text([
			f.style.length && label("款号 ", "Style ") + list(f.style),
			f.customer.length && label("客户 ", "Customer ") + list(f.customer),
			this.inspectorPicks.qa.length && label("QA组 ", "QA group ") + groupText("qa"),
			this.inspectorPicks.production.length && label("生产组 ", "Production group ") + groupText("production"),
			f.stage && stageLabel(f.stage),
			f.workshop.length && label("组别 ", "Work group ") + list(f.workshop)
		].filter(Boolean).join(" · "));
	};

	WorkerQualityDashboard.prototype.bind = function () {
		var me = this;
		var $w = $(this.wrapper).find(".page-content");
		$w.on("change.wqd", ".wqd-from, .wqd-to", function () {
			me.filters.from_date = $w.find(".wqd-from").val();
			me.filters.to_date = $w.find(".wqd-to").val();
			me.filters.period = "";
			me.load();
		});
		$w.on("click.wqd", "[data-period]", function () { me.filters.period = this.dataset.period; me.syncFilters(); me.load(); });
		$w.on("click.wqd", ".wqd-pick-style", function () { me.pickFilter("style"); });
		$w.on("click.wqd", ".wqd-pick-customer", function () { me.pickFilter("customer"); });
		$w.on("click.wqd", ".wqd-clear", function () { me.clearFilters(); });
		$w.on("click.wqd", "[data-inspectors]", function () { me.pickFilter("inspector", this.dataset.inspectors); });
		$w.on("change.wqd", ".wqd-stage", function () { me.filters.stage = this.value; me.syncFilters(); me.load(); });
		$w.on("click.wqd", ".wqd-pick-workshop", function () { me.pickFilter("workshop"); });
		$w.on("click.wqd", ".wqd-refresh", function () { me.load(); });
		$w.on("click.wqd", ".wqd-full", function () {
			if (document.fullscreenElement) {
				document.exitFullscreen();
				$("body").removeClass("wqd-fullscreen");
			} else {
				document.documentElement.requestFullscreen();
				$("body").addClass("wqd-fullscreen");
			}
		});
	};

	WorkerQualityDashboard.prototype.subscribe = function () {
		var me = this;
		this.onUpdate = function () {
			if (document.hidden) {
				me.stale = true;
				return;
			}
			clearTimeout(me.debounceTimer);
			me.debounceTimer = setTimeout(function () { if (!me.destroyed) me.load(); }, DEBOUNCE_MS);
		};
		this.onConnect = function () { me.updateStatus(); me.load(); };
		this.onDisconnect = function () { me.updateStatus(); };

		frappe.realtime.on(EVENT, this.onUpdate);
		frappe.realtime.on("connect", this.onConnect);
		frappe.realtime.on("disconnect", this.onDisconnect);
		this.onVisible = function () {
			if (!document.hidden && me.stale && !me.destroyed) me.load();
		};
		document.addEventListener("visibilitychange", this.onVisible);
		this.updateStatus();
	};

	WorkerQualityDashboard.prototype.updateStatus = function () {
		var $w = $(this.wrapper).find(".page-content");
		var connected = !!frappe.realtime.socket?.connected;
		var live = connected && !this.refreshFailed;
		var polling = !connected && this.hasData && !this.refreshFailed;
		var statusText = this.refreshFailed ? label("刷新失败，请重试", "Refresh failed. Try again.") :
			live ? label("实时连接正常", "Live") :
			polling ? label("定时刷新 · 每60秒", "Auto-refresh every 60s") : label("正在加载…", "Loading…");
		$w.find(".wqd-dot").toggleClass("on", live).toggleClass("polling", polling);
		$w.find(".wqd-status-text").text(statusText);
	};

	WorkerQualityDashboard.prototype.requestArgs = function () {
		var args = {};
		Object.entries(this.filters).forEach(([key, value]) => {
			args[key] = Array.isArray(value) ? JSON.stringify(value) : value;
		});
		return args;
	};

	WorkerQualityDashboard.prototype.load = function () {
		var me = this;
		var mySeq = ++this.seq;
		this.stale = false;
		this.loadedAt = Date.now();
		frappe
			.xcall("knitwear_qc.api.get_worker_quality_dashboard", this.requestArgs())
			.then(function (data) {
				if (me.destroyed || mySeq !== me.seq) return;
				me.render(data);
				me.syncFilters(data.filters);
				me.hasData = true;
				me.refreshFailed = false;
				me.updateStatus();
			})
			.catch(function () {
				if (me.destroyed || mySeq !== me.seq) return;
				me.refreshFailed = true;
				me.updateStatus();
			});
	};

	WorkerQualityDashboard.prototype.render = function (data) {
		var $w = $(this.wrapper).find(".page-content");
		var t = data.totals || {};

		$w.find(".wqd-t-sample").text(fmt(t.sample));
		var totalDefects = t.defects != null ? t.defects : t.defective;
		var totalDefective = t.defective != null ? t.defective : totalDefects;
		var totalDefectiveRate = t.defective_rate != null ? t.defective_rate : (t.sample ? (totalDefective / t.sample * 100) : 0);
		$w.find(".wqd-t-defective").text(fmt(totalDefective));
		$w.find(".wqd-t-defective-rate").text((totalDefectiveRate || 0).toFixed(2) + "%");
		$w.find(".wqd-t-defects").text(fmt(totalDefects));
		$w.find(".wqd-t-rate").text((t.rate || 0).toFixed(2) + "%");
		$w.find(".wqd-kpi-rate").toggleClass("bad", rateBad(t.rate)).toggleClass("good", !rateBad(t.rate));
		$w.find(".wqd-kpi-drate").toggleClass("bad", rateBad(totalDefectiveRate)).toggleClass("good", !rateBad(totalDefectiveRate));
		$w.find(".wqd-t-qc").html(fmt(t.qc_count) + ' <span style="font-size:13px;color:#9aa0a6">/ ' + fmt(t.inspections) + "</span>");

		var rows = data.rows || [];
		var maxRate = Math.max.apply(null, rows.map(function (r) { return r.rate || 0; }).concat([1]));
		var rowDefectiveRate = function (r) {
			var defective = r.defective != null ? r.defective : (r.defects != null ? r.defects : 0);
			return r.defective_rate != null ? r.defective_rate : (r.sample ? (defective / r.sample * 100) : 0);
		};
		var maxDefectiveRate = Math.max.apply(null, rows.map(function (r) { return rowDefectiveRate(r) || 0; }).concat([1]));
		var html = rows.length
			? '<table class="wqd-table"><thead><tr><th style="width:42px">' + bi("编号", "No.") + '</th><th class="wqd-th-style">' + bi("客人款号", "Style") + '</th><th class="wqd-th-customer">' + bi("客人", "Customer") + '</th><th class="wqd-th-group">' + bi("组别", "Group") + '</th>' +
				'<th style="text-align:right">' + bi("样本件数", "Samples") + '</th><th style="text-align:right">' + bi("疵点数", "Defects") + '</th><th style="width:105px">' + bi("疵点率", "Defect rate") + '</th><th style="text-align:right">' + bi("疵品数", "Defective") + '</th><th class="wqd-th-drate">' + bi("疵品率", "Defective rate") + '</th><th>' + bi("查货QC", "QC") + '</th><th style="text-align:right">' + bi("单据数量", "Reports") + '</th></tr></thead><tbody>' +
				rows.map(function (r) {
					var defects = r.defects != null ? r.defects : r.defective;
					var defective = r.defective != null ? r.defective : defects;
					var defectiveRate = rowDefectiveRate(r) || 0;
					return "<tr>" +
						'<td class="wqd-rank">' + r.rank + "</td>" +
						'<td class="wqd-style">' + esc(r.customer_style || "未填写 -") + "</td>" +
						'<td class="wqd-customer" data-label="' + biAttr("客人", "Customer") + '">' + esc(r.customer || "未填写 -") + "</td>" +
						'<td class="wqd-group" data-label="' + biAttr("组别", "Group") + '">' + esc(r.work_group || "A") + "</td>" +
						'<td data-label="' + biAttr("样本件数", "Samples") + '" style="text-align:right">' + fmt(r.sample) + "</td>" +
						'<td data-label="' + biAttr("疵点数", "Defects") + '" style="text-align:right">' + fmt(defects) + "</td>" +
						'<td class="wqd-rate-cell" data-label="' + biAttr("疵点率", "Defect rate") + '"><span class="wqd-rate" style="color:' + rateColor(r.rate) + '">' + (r.rate || 0).toFixed(2) + "%</span>" +
						'<div class="wqd-bar"><i style="background:' + rateColor(r.rate) + ';width:' + Math.min(100, (r.rate / maxRate) * 100) + '%"></i></div></td>' +
						'<td data-label="' + biAttr("疵品数", "Defective") + '" style="text-align:right">' + fmt(defective) + "</td>" +
						'<td class="wqd-drate" data-label="' + biAttr("疵品率", "Defective rate") + '"><span class="wqd-rate" style="color:' + rateColor(defectiveRate) + '">' + defectiveRate.toFixed(2) + "%</span>" +
						'<div class="wqd-bar"><i style="background:' + rateColor(defectiveRate) + ';width:' + Math.min(100, (defectiveRate / maxDefectiveRate) * 100) + '%"></i></div></td>' +
						'<td class="wqd-qc" data-label="' + biAttr("查货QC", "QC") + '">' + esc(r.qc) + "</td>" +
						'<td data-label="' + biAttr("单据数量", "Reports") + '" style="text-align:right;color:#9aa0a6">' + fmt(r.inspections) + "</td>" +
						"</tr>";
				}).join("") +
				"</tbody></table>"
			: '<div class="wqd-empty">' + bi("所选条件下暂无已提交的质检单", "No submitted inspections for these filters") + "</div>";
		$w.find(".wqd-rows").html(html);

		var mix = data.defect_mix || [];
		var maxQty = Math.max.apply(null, mix.map(function (d) { return d.qty || 0; }).concat([1]));
		var mixHtml = mix.length
			? mix.map(function (d) {
					var code = d.code || "";
					var zh = d.name_zh || "";
					var head = code && zh ? code + " · " + zh : (code || zh);
					var lines = '<span class="l1">' + esc(head) + "</span>" +
						(d.name_en ? '<span class="l2">' + esc(d.name_en) + "</span>" : "") +
						(d.name_kh ? '<span class="l3">' + esc(d.name_kh) + "</span>" : "");
					return '<div class="wqd-defect"><span class="c">' + fmt(d.qty) + '</span><span class="b"><i style="width:' + Math.min(100, (d.qty / maxQty) * 100) + '%"></i></span><span class="n">' + lines + "</span></div>";
				}).join("")
			: '<div class="wqd-empty">' + bi("暂无疵点记录", "No defects recorded") + "</div>";
		$w.find(".wqd-mix").html(mixHtml);

		$w.find(".wqd-updated").text(label("最近更新 ", "Last updated ") + (data.generated_at || "—"));
	};

	WorkerQualityDashboard.prototype.destroy = function () {
		this.destroyed = true;
		this.filterDialog?.hide();
		$(this.wrapper).find(".page-content").off(".wqd");
		clearInterval(this.timer);
		clearTimeout(this.debounceTimer);
		if (this.onUpdate) frappe.realtime.off(EVENT, this.onUpdate);
		if (this.onConnect) frappe.realtime.off("connect", this.onConnect);
		if (this.onDisconnect) frappe.realtime.off("disconnect", this.onDisconnect);
		if (this.onVisible) document.removeEventListener("visibilitychange", this.onVisible);
	};

	// Frappe v16 renders the page title as a plain-text breadcrumb (set_title strips HTML) and
	// repaints it on every route change, so redraw the last crumb with English on its own line
	// after each paint. The browser tab title stays plain text.
	var PAGE_TITLE = "QA品质实时看板 QA Quality Dashboard";
	function bilingualTitle(page) {
		var paint = page.render_breadcrumbs.bind(page);
		page.render_breadcrumbs = function () {
			paint();
			this.$title_area?.find(".es-breadcrumbs__label").last()
				.addClass("wqd-title").html(bi("QA品质实时看板", "QA Quality Dashboard"));
		};
		page.render_breadcrumbs();
	}

	frappe.pages["worker-quality-dashboard"].on_page_load = function (wrapper) {
		var page = frappe.ui.make_app_page({
			parent: wrapper,
			title: PAGE_TITLE,
			single_column: true,
		});
		wrapper.wqd = new WorkerQualityDashboard(wrapper, page);
		page.wqd = wrapper.wqd;
		bilingualTitle(page);
	};

	frappe.pages["worker-quality-dashboard"].on_page_show = function (wrapper) {
		if (!wrapper.wqd) {
			wrapper.wqd = new WorkerQualityDashboard(wrapper, wrapper.page);
			wrapper.page.wqd = wrapper.wqd;
		}
	};

	frappe.pages["worker-quality-dashboard"].on_page_hide = function (wrapper) {
		if (wrapper.wqd) {
			wrapper.wqd.destroy();
			wrapper.wqd = null;
		}
	};
})();
