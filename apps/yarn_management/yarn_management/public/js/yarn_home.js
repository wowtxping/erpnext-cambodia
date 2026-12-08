(function () {
	"use strict";

	const HOME_CARDS = [
		{ id: "dashboard", zh: "纱线看板", en: "Yarn Dashboard", km: "ផ្ទាំងគ្រប់គ្រងអំបោះ", route: ["yarn-dashboard"], icon: "grid", color: "#1d4ed8", bg: "#eff6ff", badge_key: "in_stock_count", badge_prefix: "在库" },
		{ id: "receipt", zh: "纱线接收", en: "Yarn Receiving", km: "ទទួលអំបោះ", route: ["List", "Yarn Receipt"], icon: "inbox", color: "#15803d", bg: "#f0fdf4", badge_key: "", badge_prefix: "" },
		{ id: "records", zh: "纱线记录", en: "Yarn Records", km: "កំណត់ត្រាអំបោះ", route: ["List", "Yarn Record"], icon: "list", color: "#0e7490", bg: "#ecfeff", badge_key: "", badge_prefix: "" },
		{ id: "qc", zh: "纱线质检", en: "AQL 2.5 QC", km: "ត្រួតពិនិត្យគុណភាព", route: ["List", "Yarn Quality Inspection"], icon: "search", color: "#22c55e", bg: "#ecfdf5", badge_key: "pending_qc_count", badge_prefix: "待检" },
		{ id: "shade_card", zh: "缸差对色表", en: "Dye Lot Shade Card", km: "តារាងប្រៀបធៀបពណ៌", route: ["List", "Yarn Shade Lot Card"], icon: "image", color: "#7e22ce", bg: "#faf5ff", badge_key: "pending_shade_count", badge_prefix: "待制卡" },
		{ id: "issue", zh: "纱线出库", en: "Issue Yarn", km: "បញ្ចេញអំបោះ", route: ["List", "Yarn Issue"], icon: "upload", color: "#2563eb", bg: "#eff6ff", badge_key: "pending_issue_count", badge_prefix: "待签" },
		{ id: "return", zh: "纱线退仓", en: "Return Yarn", km: "ប្រគល់អំបោះត្រឡប់", route: ["List", "Yarn Return"], icon: "rotate-ccw", color: "#c2410c", bg: "#fff7ed", badge_key: "pending_return_count", badge_prefix: "待收" },
		{ id: "topup", zh: "补纱申请", en: "Yarn Top-up Request", km: "ស្នើសុំអំបោះបន្ថែម", route: ["List", "Yarn Top-up Request"], icon: "plus-circle", color: "#b45309", bg: "#fffbeb", badge_key: "pending_topup_count", badge_prefix: "待办" },
		{ id: "standards", zh: "成分标准设置", en: "Fiber Standards", km: "ស្តង់ដារសរសៃអំបោះ", route: ["List", "Yarn Fiber Standard"], icon: "sliders", color: "#0f766e", bg: "#f0fdfa", badge_key: "", badge_prefix: "" },
		{ id: "shelves", zh: "货架位置", en: "Shelf Locations", km: "ទីតាំងធ្នើរស្តុក", route: ["List", "Yarn Shelf Location"], icon: "map-pin", color: "#475569", bg: "#f8fafc", badge_key: "", badge_prefix: "" },
	];

	const SVG_PATHS = {
		grid: '<rect x="3" y="3" width="7" height="7" rx="1"></rect><rect x="14" y="3" width="7" height="7" rx="1"></rect><rect x="14" y="14" width="7" height="7" rx="1"></rect><rect x="3" y="14" width="7" height="7" rx="1"></rect>',
		inbox: '<polyline points="22 12 16 12 14 15 10 15 8 12 2 12"></polyline><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"></path>',
		list: '<line x1="8" y1="6" x2="21" y2="6"></line><line x1="8" y1="12" x2="21" y2="12"></line><line x1="8" y1="18" x2="21" y2="18"></line><line x1="3" y1="6" x2="3.01" y2="6"></line><line x1="3" y1="12" x2="3.01" y2="12"></line><line x1="3" y1="18" x2="3.01" y2="18"></line>',
		search: '<circle cx="11" cy="11" r="7"></circle><line x1="21" y1="21" x2="16.65" y2="16.65"></line>',
		image: '<rect x="3" y="3" width="18" height="18" rx="2" ry="2"></rect><circle cx="8.5" cy="8.5" r="1.5"></circle><polyline points="21 15 16 10 5 21"></polyline>',
		upload: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path><polyline points="17 8 12 3 7 8"></polyline><line x1="12" y1="3" x2="12" y2="15"></line>',
		"rotate-ccw": '<polyline points="1 4 1 10 7 10"></polyline><path d="M3.51 15a9 9 0 1 0 2.13-9.36L1 10"></path>',
		sliders: '<line x1="4" y1="21" x2="4" y2="14"></line><line x1="4" y1="10" x2="4" y2="3"></line><line x1="12" y1="21" x2="12" y2="12"></line><line x1="12" y1="8" x2="12" y2="3"></line><line x1="20" y1="21" x2="20" y2="16"></line><line x1="20" y1="12" x2="20" y2="3"></line><line x1="1" y1="14" x2="7" y2="14"></line><line x1="9" y1="8" x2="15" y2="8"></line><line x1="17" y1="16" x2="23" y2="16"></line>',
		"plus-circle": '<circle cx="12" cy="12" r="10"></circle><line x1="12" y1="8" x2="12" y2="16"></line><line x1="8" y1="12" x2="16" y2="12"></line>',
		"map-pin": '<path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"></path><circle cx="12" cy="10" r="3"></circle>',
	};

	function injectStyles() {
		if (document.getElementById("yarn-home-grid-css")) return;
		$("<style id='yarn-home-grid-css'>").html(`
body.yarn-home-active #page-Workspaces .codex-editor { display: none !important; }
#yarn-home-grid-root { display: flex; flex-direction: column; gap: 12px; padding: 6px 2px 24px; width: 100%; box-sizing: border-box; }
.yarn-home-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; width: 100%; box-sizing: border-box; }
.yarn-home-card {
	min-width: 0; width: 100%; border: 1px solid #cbd5e1; border-radius: 14px; background: #ffffff;
	padding: 13px 12px; text-align: left; cursor: pointer; display: flex; flex-direction: column;
	justify-content: space-between; gap: 8px; box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05); box-sizing: border-box;
}
.yarn-home-card-top { display: flex; align-items: center; justify-content: space-between; gap: 6px; }
.yarn-home-icon { width: 36px; height: 36px; border-radius: 10px; display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0; }
.yarn-home-badge { display: inline-flex; align-items: center; padding: 2px 7px; border-radius: 999px; font-size: 11px; font-weight: 700; white-space: nowrap; }
.yarn-home-zh { font-size: 15px; font-weight: 800; color: #0f172a; line-height: 1.25; word-break: break-word; }
.yarn-home-en { font-size: 12px; font-weight: 600; color: #475569; line-height: 1.25; margin-top: 2px; word-break: break-word; }
.yarn-home-km { font-size: 12px; color: #334155; line-height: 1.45; margin-top: 2px;
	font-family: "Noto Sans Khmer", "Khmer OS", "Khmer OS System", system-ui, sans-serif; word-break: break-word; }
@media (max-width: 991px) {
	.yarn-home-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
	.yarn-home-card { padding: 12px 10px; }
}
@media (max-width: 375px) {
	.yarn-home-grid { gap: 8px; }
	.yarn-home-card { padding: 10px 9px; }
	.yarn-home-zh { font-size: 14px; }
	.yarn-home-en, .yarn-home-km { font-size: 11.5px; }
}
		`).appendTo("head");
	}

	function isYarnWorkspace() {
		if (window.frappe && frappe.get_route) {
			const r = frappe.get_route() || [];
			if (r.length) {
				return r[0] === "Workspaces" && r[1] === "Yarn Management";
			}
		}
		const path = (window.location.pathname || "").replace(/\/+$/, "").toLowerCase();
		return path === "/desk/yarn-management";
	}

	function escapeHtml(val) {
		return frappe.utils.escape_html(val == null ? "" : String(val));
	}

	function iconHtml(iconName, color) {
		const inner = SVG_PATHS[iconName];
		if (!inner) return '<span style="font-weight:800;color:' + color + ';">●</span>';
		return (
			'<svg class="yarn-svg-icon" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="' +
			color +
			'" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
			inner +
			"</svg>"
		);
	}

	function renderCards($host, counts) {
		injectStyles();
		let $root = $host.find("#yarn-home-grid-root");
		if (!$root.length) {
			$root = $('<div id="yarn-home-grid-root"></div>').prependTo($host);
		}
		let html = '<div class="yarn-home-grid">';
		HOME_CARDS.forEach((c) => {
			const countVal = c.badge_key && counts ? counts[c.badge_key] : null;
			const hasBadge = countVal != null && Number(countVal) > 0;
			html += '<button type="button" class="yarn-home-card" data-yarn-card="' + escapeHtml(c.id) + '" style="border-top:3px solid ' + c.color + ';">';
			html += '<div class="yarn-home-card-top">';
			html += '<span class="yarn-home-icon" style="background:' + c.bg + ";color:" + c.color + ';">' + iconHtml(c.icon, c.color) + "</span>";
			if (hasBadge) {
				html += '<span class="yarn-home-badge" style="background:' + c.bg + ";color:" + c.color + ';">' + escapeHtml(c.badge_prefix + " " + countVal) + "</span>";
			}
			html += "</div><div>";
			html += '<div class="yarn-home-zh">' + escapeHtml(c.zh) + "</div>";
			html += '<div class="yarn-home-en">' + escapeHtml(c.en) + "</div>";
			html += '<div class="yarn-home-km">' + escapeHtml(c.km) + "</div>";
			html += "</div></button>";
		});
		html += "</div>";
		$root.html(html);

		$root.find("[data-yarn-card]").on("click", function () {
			const id = $(this).attr("data-yarn-card");
			if (id === "standards" && window.YarnUI && window.YarnUI.openFiberStandardsModal) {
				window.YarnUI.openFiberStandardsModal();
				return;
			}
			const card = HOME_CARDS.find((x) => x.id === id);
			if (card && card.route) frappe.set_route.apply(frappe, card.route);
		});
	}

	let syncTimer = null;
	let inFlight = false;
	let lastFetchedAt = 0;

	function syncYarnHome() {
		if (!window.frappe) return;
		if (!isYarnWorkspace()) {
			$("body").removeClass("yarn-home-active");
			$("#yarn-home-grid-root").remove();
			return;
		}
		const $host = $("#page-Workspaces .layout-main-section").first();
		if (!$host.length) return;
		$("body").addClass("yarn-home-active");
		renderCards($host, window.__yarn_home_counts || null);

		const now = Date.now();
		if (inFlight || (window.__yarn_home_counts && now - lastFetchedAt < 2000)) {
			return;
		}
		inFlight = true;
		frappe
			.xcall("yarn_management.api.get_home_summary")
			.then((counts) => {
				window.__yarn_home_counts = counts || {};
				lastFetchedAt = Date.now();
				if (isYarnWorkspace()) renderCards($host, window.__yarn_home_counts);
			})
			.catch(() => {})
			.finally(() => {
				inFlight = false;
			});
	}

	function scheduleSync() {
		if (syncTimer) clearTimeout(syncTimer);
		syncTimer = setTimeout(() => {
			syncTimer = null;
			syncYarnHome();
		}, 120);
	}

	$(document).on("app_ready page-change", scheduleSync);
	if (window.frappe && frappe.router && typeof frappe.router.on === "function") {
		frappe.router.on("change", scheduleSync);
	}
})();
