(function () {
	"use strict";

	const GROUPS = [
		{
			id: "qa",
			zh: "QA组",
			en: "QA Team",
			accent: "#2563eb",
			cards: [
				{
					id: "start",
					zh: "开始验货",
					en: "Start Inspection",
					action: "start",
					icon: "play-circle",
					color: "#2563eb",
					bg: "#eff6ff",
					badge_key: "my_draft_count",
					badge_zh: "草稿",
					badge_en: "Draft",
				},
				{
					id: "qi",
					zh: "QA质检单",
					en: "QA Inspection Forms",
					category: "qa_forms",
					route: ["qc-forms", "qa"],
					icon: "clipboard-check",
					color: "#059669",
					bg: "#ecfdf5",
				},
				{
					id: "meeting",
					zh: "产前会",
					en: "Pre-Production Meeting",
					route: ["List", "Quality Meeting"],
					badge_key: "today_meeting_count",
					icon: "users",
					color: "#7c3aed",
					bg: "#f5f3ff",
				},
				{
					id: "initial",
					zh: "首件",
					en: "First Piece",
					route: ["List", "Quality Inspection"],
					badge_key: "qi_stage_initial",
					filters: { inspection_stage: "首件 Initial" },
					icon: "check-square",
					color: "#2563eb",
					bg: "#eff6ff",
				},
				{
					id: "inline",
					zh: "中期",
					en: "In-line",
					route: ["List", "Quality Inspection"],
					badge_key: "qi_stage_mid",
					filters: { inspection_stage: "中期 In-line" },
					icon: "clock",
					color: "#0891b2",
					bg: "#ecfeff",
				},
				{
					id: "prefinal",
					zh: "预尾期",
					en: "Pre-Final",
					route: ["List", "Quality Inspection"],
					badge_key: "qi_stage_prefinal",
					filters: { inspection_stage: "预尾期 Prefinal" },
					icon: "calendar-clock",
					color: "#d97706",
					bg: "#fffbeb",
				},
				{
					id: "final",
					zh: "尾期",
					en: "Final",
					route: ["List", "Quality Inspection"],
					badge_key: "qi_stage_final",
					filters: { inspection_stage: "尾期 Final" },
					icon: "flag",
					color: "#9333ea",
					bg: "#faf5ff",
				},
				{
					id: "knitting_patrol",
					zh: "织机巡检QC报告",
					en: "Knitting Patrol QC",
					route: ["List", "QC Knitting Patrol Report"],
					badge_key: "qc_knitting_patrol_today",
					icon: "search",
					color: "#0f766e",
					bg: "#f0fdfa",
				},
				{
					id: "linking_patrol",
					zh: "缝盘巡检QC报告",
					en: "Linking Patrol QC",
					route: ["List", "QC Linking Patrol Report"],
					badge_key: "qc_linking_patrol_today",
					icon: "link",
					color: "#7c3aed",
					bg: "#f5f3ff",
				},
				{
					id: "label_patrol",
					zh: "车缝巡检QC报告",
					en: "Sewing Patrol QC",
					route: ["List", "QC Label Patrol Report"],
					badge_key: "qc_label_patrol_today",
					icon: "scissors",
					color: "#be123c",
					bg: "#fff1f2",
				},
				{
					id: "special_spot",
					zh: "特殊工序抽查报告",
					en: "Special Process Spot Check",
					route: ["List", "QC Special Process Spot Check"],
					badge_key: "qc_special_spot_today",
					icon: "star",
					color: "#ea580c",
					bg: "#fff7ed",
				},
				{
					id: "qa_dashboard",
					zh: "QA品质实时看板",
					en: "QA Quality Dashboard",
					route: ["worker-quality-dashboard"],
					badge_key: "today_qc_total",
					icon: "activity",
					color: "#0d9488",
					bg: "#f0fdfa",
				},
			],
		},
		{
			id: "prod",
			zh: "生产组",
			en: "Production Team",
			accent: "#d97706",
			cards: [
				{
					id: "prod_forms",
					zh: "生产质检单",
					en: "Production QC Forms",
					category: "prod_forms",
					route: ["qc-forms", "production"],
					icon: "clipboard-check",
					color: "#d97706",
					bg: "#fffbeb",
				},
				{
					id: "knitting",
					zh: "织机",
					en: "Knitting",
					route: ["List", "Quality Inspection"],
					badge_key: "qi_stage_knitting",
					filters: { inspection_stage: "织机 Knitting" },
					icon: "grid",
					color: "#0f766e",
					bg: "#f0fdfa",
				},
				{
					id: "linking",
					zh: "缝盘",
					en: "Linking",
					route: ["List", "Quality Inspection"],
					badge_key: "qi_stage_linking",
					filters: { inspection_stage: "缝盘 Linking" },
					icon: "link",
					color: "#7c3aed",
					bg: "#f5f3ff",
				},
				{
					id: "finishing",
					zh: "后整",
					en: "Finishing",
					route: ["List", "Quality Inspection"],
					badge_key: "qi_stage_finishing",
					filters: { inspection_stage: "后整 Finishing" },
					icon: "package",
					color: "#b45309",
					bg: "#fffbeb",
				},
				{
					id: "panel",
					zh: "查片报告",
					en: "Panel Inspection",
					// 查片报告有两种单据：质检单「查片报告」阶段 + QC Panel Inspection Report（QC-CP-），
					// 卡片打开生产质检单列表并选好「查片报告」类型，两种一起显示
					route: ["qc-forms", "production"],
					badge_key: "qi_stage_panel",
					filters: { types: "panel" },
					icon: "layers",
					color: "#2563eb",
					bg: "#eff6ff",
				},
				{
					id: "seam",
					zh: "查缝报告",
					en: "Seam Inspection",
					route: ["List", "QC Seam Inspection Report"],
					badge_key: "qc_seam_today",
					icon: "search",
					color: "#0f766e",
					bg: "#f0fdfa",
				},
				{
					id: "linking_light",
					zh: "挑撞照灯报告",
					en: "Trimming Light Check",
					route: ["List", "QC Linking Light Inspection"],
					badge_key: "qc_linking_light_today",
					icon: "lightbulb",
					color: "#ca8a04",
					bg: "#fefce8",
				},
				{
					id: "wash_sheet",
					zh: "洗水工艺单",
					en: "Wash Process Sheet",
					route: ["List", "QC Wash Process Sheet"],
					badge_key: "qc_wash_sheet_today",
					icon: "file-text",
					color: "#0e7490",
					bg: "#ecfeff",
				},
				{
					id: "washing_patrol",
					zh: "洗水抽查报告",
					en: "Washing Spot Check",
					route: ["List", "QC Washing Patrol Report"],
					badge_key: "qc_washing_patrol_today",
					icon: "droplet",
					color: "#0891b2",
					bg: "#ecfeff",
				},
				{
					id: "button_pull",
					zh: "纽扣拉力测试记录",
					en: "Button Pull Test",
					route: ["List", "QC Button Pull Test Record"],
					badge_key: "qc_button_pull_today",
					icon: "shield",
					color: "#b45309",
					bg: "#fffbeb",
				},
				{
					id: "prefinal_qc",
					zh: "前查QC报告",
					en: "Pre-Final QC",
					route: ["List", "QC Pre-Final Inspection"],
					badge_key: "qc_prefinal_today",
					icon: "search",
					color: "#4f46e5",
					bg: "#eef2ff",
				},
				{
					id: "prefinal_light",
					zh: "前查照灯报告",
					en: "Pre-Final Light Check",
					route: ["List", "QC Pre-Final Light Inspection"],
					badge_key: "qc_prefinal_light_today",
					icon: "lightbulb",
					color: "#9333ea",
					bg: "#faf5ff",
				},
				{
					id: "pressing",
					zh: "烫衣度尺报告",
					en: "Pressing Measurement",
					route: ["List", "QC Pressing Measurement Report"],
					badge_key: "qc_pressing_today",
					icon: "ruler",
					color: "#c2410c",
					bg: "#fff7ed",
				},
				{
					id: "recheck",
					zh: "复查QC报告",
					en: "Recheck QC",
					route: ["List", "QC Recheck Report"],
					badge_key: "qc_recheck_today",
					icon: "rotate-ccw",
					color: "#e11d48",
					bg: "#fff1f2",
				},
				{
					id: "final_qc",
					zh: "总查QC报告",
					en: "Final QC",
					route: ["List", "QC Final Inspection"],
					badge_key: "qc_final_today",
					icon: "check-circle",
					color: "#059669",
					bg: "#ecfdf5",
				},
				{
					id: "packing_tag",
					zh: "包装挂牌抽查报告",
					en: "Packing Tag Audit",
					route: ["List", "QC Packing Tag Audit"],
					badge_key: "qc_packing_tag_today",
					icon: "tag",
					color: "#d97706",
					bg: "#fffbeb",
				},
				{
					id: "nine_point",
					zh: "九点测试报告",
					en: "Nine-Point Test",
					route: ["List", "QC Nine-Point Test Report"],
					badge_key: "qc_nine_point_today",
					icon: "grid-3x3",
					color: "#0284c7",
					bg: "#eff6ff",
				},
				{
					id: "needle",
					zh: "检针报告",
					en: "Needle Detection",
					route: ["List", "QC Needle Detection Report"],
					badge_key: "qc_needle_today",
					icon: "magnet",
					color: "#475569",
					bg: "#f8fafc",
				},
				{
					id: "moisture",
					zh: "服装湿度检测报告",
					en: "Garment Moisture Test",
					route: ["List", "QC Garment Moisture Test Report"],
					badge_key: "qc_moisture_today",
					icon: "thermometer",
					color: "#0d9488",
					bg: "#f0fdfa",
				},
				{
					id: "special_full",
					zh: "特殊工序全检报告",
					en: "Special Process Full Inspection",
					route: ["List", "QC Special Process Full Inspection"],
					badge_key: "qc_special_full_today",
					icon: "star",
					color: "#c2410c",
					bg: "#fff7ed",
				},
			],
		},
	];

	// 分类按钮：点开合并列表页 /desk/qc-forms/<qa|production>（knitwear_qc.qc_form_list 同一套分类）。
	// 这里的卡片 id 只用来把徽标加总。QA质检单 = 4 个阶段 + 织机/缝盘/车缝巡检QC报告；其余归生产质检单。
	const CATEGORIES = {
		qa_forms: {
			zh: "QA质检单",
			en: "QA Inspection Forms",
			cards: ["initial", "inline", "prefinal", "final", "knitting_patrol", "linking_patrol", "label_patrol", "special_spot"],
		},
		prod_forms: {
			zh: "生产质检单",
			en: "Production QC Forms",
			cards: [
				"knitting",
				"linking",
				"finishing",
				"panel",
				"seam",
				"linking_light",
				"wash_sheet",
				"washing_patrol",
				"button_pull",
				"prefinal_qc",
				"prefinal_light",
				"pressing",
				"recheck",
				"final_qc",
				"packing_tag",
				"nine_point",
				"needle",
				"moisture",
				"special_full",
			],
		},
	};

	const CARD_BY_ID = {};
	GROUPS.forEach((g) => g.cards.forEach((c) => (CARD_BY_ID[c.id] = c)));

	function categoryCount(categoryId, counts) {
		const category = CATEGORIES[categoryId];
		if (!category || !counts) return null;
		return category.cards.reduce((sum, id) => {
			const card = CARD_BY_ID[id];
			return sum + (Number(card && card.badge_key ? counts[card.badge_key] : 0) || 0);
		}, 0);
	}

	const SVG_PATHS = {
		"play-circle": '<circle cx="12" cy="12" r="9"></circle><polygon points="10 8 16 12 10 16 10 8"></polygon>',
		"clipboard-check": '<rect x="8" y="2" width="8" height="4" rx="1" ry="1"></rect><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"></path><path d="m9 14 2 2 4-4"></path>',
		users: '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"></path><circle cx="9" cy="7" r="4"></circle><path d="M23 21v-2a4 4 0 0 0-3-3.87"></path><path d="M16 3.13a4 4 0 0 1 0 7.75"></path>',
		"check-square": '<polyline points="9 11 12 14 22 4"></polyline><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"></path>',
		clock: '<circle cx="12" cy="12" r="9"></circle><polyline points="12 7 12 12 15 14"></polyline>',
		"calendar-clock": '<rect x="3" y="4" width="18" height="17" rx="2"></rect><line x1="16" y1="2" x2="16" y2="6"></line><line x1="8" y1="2" x2="8" y2="6"></line><line x1="3" y1="10" x2="21" y2="10"></line><circle cx="12" cy="16" r="3"></circle><polyline points="12 14.5 12 16 13 16.8"></polyline>',
		flag: '<path d="M4 22V4"></path><path d="M4 4h11l-1.5 3L15 10H4"></path>',
		activity: '<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"></polyline>',
		grid: '<rect x="3" y="3" width="7" height="7" rx="1"></rect><rect x="14" y="3" width="7" height="7" rx="1"></rect><rect x="3" y="14" width="7" height="7" rx="1"></rect><rect x="14" y="14" width="7" height="7" rx="1"></rect>',
		link: '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"></path><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"></path>',
		package: '<path d="m7.5 4.27 9 5.15"></path><path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"></path><path d="m3.3 7 8.7 5 8.7-5"></path><path d="M12 22V12"></path>',
		search: '<circle cx="11" cy="11" r="7"></circle><line x1="21" y1="21" x2="16.65" y2="16.65"></line>',
		lightbulb: '<path d="M9 18h6"></path><path d="M10 22h4"></path><path d="M12 2a7 7 0 0 0-4 12.7V17h8v-2.3A7 7 0 0 0 12 2Z"></path>',
		droplet: '<path d="M12 2.7 6.4 8.3a8 8 0 1 0 11.2 0L12 2.7Z"></path>',
		"file-text": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path><polyline points="14 2 14 8 20 8"></polyline><line x1="16" y1="13" x2="8" y2="13"></line><line x1="16" y1="17" x2="8" y2="17"></line>',
		scissors: '<circle cx="6" cy="6" r="3"></circle><circle cx="6" cy="18" r="3"></circle><line x1="20" y1="4" x2="8.12" y2="15.88"></line><line x1="14.47" y1="14.48" x2="20" y2="20"></line><line x1="8.12" y1="8.12" x2="12" y2="12"></line>',
		shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z"></path><path d="m9 12 2 2 4-4"></path>',
		ruler: '<path d="M21.3 8.7 8.7 21.3a1 1 0 0 1-1.4 0L2.7 16.7a1 1 0 0 1 0-1.4L15.3 2.7a1 1 0 0 1 1.4 0l4.6 4.6a1 1 0 0 1 0 1.4Z"></path><path d="m7.5 10.5 2 2"></path><path d="m10.5 7.5 2 2"></path><path d="m13.5 4.5 2 2"></path><path d="m4.5 13.5 2 2"></path>',
		"rotate-ccw": '<polyline points="1 4 1 10 7 10"></polyline><path d="M3.5 15a9 9 0 1 0 2.1-9.4L1 10"></path>',
		"check-circle": '<path d="M22 11.1V12a10 10 0 1 1-5.9-9.1"></path><polyline points="22 4 12 14 9 11"></polyline>',
		tag: '<path d="M20.6 13.4 12 22l-9-9V3h10l7.6 7.6a2 2 0 0 1 0 2.8Z"></path><circle cx="7.5" cy="7.5" r="1.5"></circle>',
		magnet: '<path d="M6 3v9a6 6 0 0 0 12 0V3"></path><path d="M6 3h4"></path><path d="M14 3h4"></path><path d="M6 8h4"></path><path d="M14 8h4"></path>',
		"grid-3x3": '<rect x="3" y="3" width="6" height="6" rx="1"></rect><rect x="9" y="3" width="6" height="6" rx="1"></rect><rect x="15" y="3" width="6" height="6" rx="1"></rect><rect x="3" y="9" width="6" height="6" rx="1"></rect><rect x="9" y="9" width="6" height="6" rx="1"></rect><rect x="15" y="9" width="6" height="6" rx="1"></rect><rect x="3" y="15" width="6" height="6" rx="1"></rect><rect x="9" y="15" width="6" height="6" rx="1"></rect><rect x="15" y="15" width="6" height="6" rx="1"></rect>',
		layers: '<polygon points="12 2 2 7 12 12 22 7 12 2"></polygon><polyline points="2 12 12 17 22 12"></polyline><polyline points="2 17 12 22 22 17"></polyline>',
		thermometer: '<path d="M14 14.8V5a3 3 0 0 0-6 0v9.8a5 5 0 1 0 6 0Z"></path><line x1="11" y1="9" x2="11" y2="16"></line>',
		star: '<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"></polygon>',
	};

	function injectStyles() {
		if (document.getElementById("qc-home-grid-css")) return;
		$("<style id='qc-home-grid-css'>").html(`
#qc-home-grid-root {
	display: none;
}
@media (max-width: 1366px) {
	body.qc-home-active #page-Workspaces .codex-editor {
		display: none !important;
	}
	body.qc-home-active #qc-home-grid-root {
		display: block;
		padding: 8px 2px 24px;
		width: 100%;
		box-sizing: border-box;
	}
	.qc-home-groups {
		display: grid;
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 14px;
		width: 100%;
		box-sizing: border-box;
		align-items: stretch;
	}
	.qc-home-group {
		min-width: 0;
		display: flex;
		flex-direction: column;
		background: #f8fafc;
		border: 1px solid #e2e8f0;
		border-radius: 18px;
		padding: 12px;
		box-sizing: border-box;
	}
	.qc-home-group-head {
		display: flex;
		align-items: baseline;
		gap: 8px;
		padding: 1px 3px 9px;
		margin-bottom: 10px;
		border-bottom: 1px dashed #dbe3ec;
	}
	.qc-home-group-name {
		font-size: 15px;
		font-weight: 800;
		color: #0f172a;
		letter-spacing: 0.2px;
	}
	.qc-home-group-name::before {
		content: "";
		display: inline-block;
		width: 8px;
		height: 8px;
		border-radius: 50%;
		background: var(--qc-accent);
		margin-right: 6px;
		vertical-align: 1px;
	}
	.qc-home-group-sub {
		font-size: 11px;
		font-weight: 600;
		color: #64748b;
	}
	.qc-home-grid {
		display: grid;
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 10px;
		width: 100%;
		box-sizing: border-box;
	}
	.qc-home-card {
		min-width: 0;
		width: 100%;
		border: 1px solid #e2e8f0;
		border-radius: 16px;
		background: #ffffff;
		padding: 12px 11px;
		min-height: 96px;
		text-align: left;
		cursor: pointer;
		display: flex;
		flex-direction: column;
		justify-content: space-between;
		gap: 9px;
		box-shadow: 0 2px 8px rgba(15, 23, 42, 0.05);
		transition: transform 0.12s ease, box-shadow 0.12s ease;
		box-sizing: border-box;
		-webkit-tap-highlight-color: transparent;
	}
	.qc-home-card:active {
		transform: scale(0.98);
	}
	.qc-home-card-top {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 6px;
		width: 100%;
	}
	.qc-home-icon {
		width: 38px;
		height: 38px;
		border-radius: 12px;
		display: inline-flex;
		align-items: center;
		justify-content: center;
		flex-shrink: 0;
	}
	.qc-home-badge {
		display: inline-flex;
		align-items: center;
		padding: 2px 8px;
		border-radius: 999px;
		font-size: 11px;
		font-weight: 700;
		white-space: nowrap;
	}
	.qc-home-text {
		min-width: 0;
	}
	.qc-home-title {
		font-size: 14px;
		font-weight: 800;
		color: #0f172a;
		line-height: 1.25;
		word-break: break-word;
	}
	.qc-home-sub {
		font-size: 10.5px;
		font-weight: 600;
		color: #64748b;
		line-height: 1.3;
		margin-top: 2px;
		word-break: break-word;
	}
}
@media (max-width: 991px) {
	.qc-home-groups {
		grid-template-columns: minmax(0, 1fr);
		gap: 12px;
	}
	.qc-home-group {
		padding: 10px;
		border-radius: 16px;
	}
}
@media (max-width: 375px) {
	.qc-home-grid {
		gap: 9px;
	}
	.qc-home-card {
		padding: 11px 10px;
		min-height: 92px;
	}
	.qc-home-title {
		font-size: 13.5px;
	}
	.qc-home-sub {
		font-size: 10px;
	}
}
		`).appendTo("head");
	}

	function isQualityWorkspace() {
		if (window.frappe && frappe.get_route) {
			const r = frappe.get_route() || [];
			if (r.length > 0) {
				return r[0] === "Workspaces" && r[1] === "Quality";
			}
		}
		const path = (window.location.pathname || "").toLowerCase().replace(/\/+$/, "");
		return path === "/desk/quality" || path === "/app/quality";
	}

	function isQcInspector() {
		return Boolean(window.frappe && Array.isArray(frappe.user_roles) && frappe.user_roles.includes("QC Inspector"));
	}

	function isChineseUi() {
		const lang = ((window.frappe && frappe.boot && frappe.boot.lang) || "zh").toLowerCase();
		return lang.startsWith("zh");
	}

	function escapeHtml(val) {
		return frappe.utils.escape_html(val == null ? "" : String(val));
	}

	function iconHtml(iconName, color) {
		const inner = SVG_PATHS[iconName];
		if (!inner) {
			return '<span style="font-weight:800;color:' + color + ';">●</span>';
		}
		return (
			'<svg class="qc-home-svg" width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="' +
			color +
			'" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
			inner +
			"</svg>"
		);
	}

	function cardHtml(card, zhUi, counts) {
		const title = zhUi ? card.zh : card.en;
		const sub = zhUi ? card.en : card.zh;
		const countVal = card.category
			? categoryCount(card.category, counts)
			: card.badge_key && counts
			? counts[card.badge_key]
			: null;
		const hasBadge = countVal !== null && countVal !== undefined;
		const badgePrefix = zhUi ? card.badge_zh || "今日" : card.badge_en || "Today";
		const badgeNum = Number(countVal) || 0;
		const badgeBg = badgeNum > 0 ? card.bg : "#f1f5f9";
		const badgeColor = badgeNum > 0 ? card.color : "#94a3b8";
		const badgeHtml = hasBadge
			? '<span class="qc-home-badge" style="background:' +
			  badgeBg +
			  ";color:" +
			  badgeColor +
			  ';">' +
			  escapeHtml(badgePrefix + " " + badgeNum) +
			  "</span>"
			: "";

		return (
			'<button type="button" class="qc-home-card" data-qc-card="' +
			escapeHtml(card.id) +
			'" style="border-top:3px solid ' +
			card.color +
			';">' +
			'<div class="qc-home-card-top">' +
			'<span class="qc-home-icon" style="background:' +
			card.bg +
			";color:" +
			card.color +
			';">' +
			iconHtml(card.icon, card.color) +
			"</span>" +
			badgeHtml +
			'</div><div class="qc-home-text">' +
			'<div class="qc-home-title">' +
			escapeHtml(title) +
			"</div>" +
			'<div class="qc-home-sub">' +
			escapeHtml(sub) +
			"</div></div></button>"
		);
	}

	function renderCards($host, counts) {
		injectStyles();
		let $root = $host.find("#qc-home-grid-root");
		if (!$root.length) {
			$root = $('<div id="qc-home-grid-root"></div>').prependTo($host);
		}

		const zhUi = isChineseUi();
		let html = '<div class="qc-home-groups">';
		GROUPS.forEach((group) => {
			html +=
				'<section class="qc-home-group" data-qc-group="' +
				escapeHtml(group.id) +
				'" style="--qc-accent:' +
				group.accent +
				';">' +
				'<div class="qc-home-group-head">' +
				'<span class="qc-home-group-name">' +
				escapeHtml(zhUi ? group.zh : group.en) +
				"</span>" +
				'<span class="qc-home-group-sub">' +
				escapeHtml(zhUi ? group.en : group.zh) +
				"</span></div>" +
				'<div class="qc-home-grid">';
			group.cards.forEach((card) => {
				html += cardHtml(card, zhUi, counts);
			});
			html += "</div></section>";
		});
		html += "</div>";
		$root.html(html);

		$root.find("[data-qc-card]").on("click", function () {
			openCard(CARD_BY_ID[$(this).attr("data-qc-card")]);
		});
	}

	function openCard(card) {
		if (!card) return;
		if (card.action === "start") {
			if (frappe.qc && typeof frappe.qc.open_start === "function") {
				frappe.qc.open_start();
			} else {
				frappe.set_route("List", "Production Order");
			}
			return;
		}
		if (card.filters) {
			frappe.route_options = Object.assign({}, card.filters);
		}
		if (card.route) {
			frappe.set_route.apply(frappe, card.route);
		}
	}

	let syncTimer = null;
	let inFlight = false;
	let lastFetchAt = 0;

	function syncQcHome() {
		if (!window.frappe) return;
		if (!isQualityWorkspace() || !isQcInspector()) {
			$("body").removeClass("qc-home-active");
			$("#qc-home-grid-root").remove();
			return;
		}

		const $host = $("#page-Workspaces .layout-main-section").first();
		if (!$host.length) return;

		$("body").addClass("qc-home-active");
		renderCards($host, window.__qc_home_counts || null);

		const now = Date.now();
		if (inFlight || (window.__qc_home_counts && now - lastFetchAt < 2000)) {
			return;
		}
		inFlight = true;
		frappe
			.xcall("knitwear_qc.api.get_qc_home_summary")
			.then((counts) => {
				lastFetchAt = Date.now();
				window.__qc_home_counts = counts || {};
				if (isQualityWorkspace() && isQcInspector()) {
					renderCards($host, window.__qc_home_counts);
				}
			})
			.catch(() => {})
			.finally(() => {
				inFlight = false;
			});
	}

	function scheduleSync() {
		if (syncTimer) {
			clearTimeout(syncTimer);
		}
		syncTimer = setTimeout(function () {
			syncTimer = null;
			syncQcHome();
		}, 120);
	}

	$(document).on("app_ready page-change", scheduleSync);
	if (window.frappe && frappe.router && typeof frappe.router.on === "function") {
		frappe.router.on("change", scheduleSync);
	}
})();
