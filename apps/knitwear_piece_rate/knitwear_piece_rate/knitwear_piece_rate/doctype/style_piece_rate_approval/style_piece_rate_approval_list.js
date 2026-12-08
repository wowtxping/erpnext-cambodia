const PRA_STATE_INDICATORS = {
	已提交: ["已提交", "orange"],
	已批准: ["已批准", "green"],
	已退回: ["已退回", "red"],
	草稿: ["草稿", "gray"],
};

const PRA_FILTER_ENDPOINT =
	"knitwear_piece_rate.knitwear_piece_rate.doctype.style_piece_rate_approval.style_piece_rate_approval.get_list_filter_options";

function resolveSupervisorName(email) {
	if (!email) return "";
	const map = window.__praUserNames || {};
	if (map[email]) return map[email];
	const info = frappe.boot && frappe.boot.user_info && frappe.boot.user_info[email];
	if (info && info.fullname) return info.fullname;
	if (frappe.user && typeof frappe.user.full_name === "function") {
		const fn = frappe.user.full_name(email);
		if (fn && fn !== email) return fn;
	}
	const local = String(email).split("@")[0] || email;
	return local ? local.charAt(0).toUpperCase() + local.slice(1) : "";
}

function injectPieceRateListStyles() {
	if (document.getElementById("pra-list-css")) return;
	$("<style id='pra-list-css'>").html(`
.pra-list .pra-list-state-bar {
	display: flex;
	flex-wrap: wrap;
	gap: 6px;
	padding: 8px 12px;
	background: var(--fg-color, #fff);
	border-bottom: 1px solid var(--border-color, #e2e8f0);
}
.pra-list .pra-list-state-btn {
	min-height: 30px;
	padding: 3px 10px;
	font-size: 12.5px;
	font-weight: 600;
	border-radius: 14px;
	border: 1px solid #d1d8dd;
	background: #f8fafc;
	color: #36414c;
	cursor: pointer;
}
.pra-list .pra-list-state-btn.active {
	background: #2490ef;
	border-color: #2490ef;
	color: #fff;
}
.pra-list .pra-active-filters {
	display: flex;
	flex-wrap: nowrap;
	align-items: center;
	gap: 5px;
	overflow-x: auto;
	-webkit-overflow-scrolling: touch;
	scrollbar-width: none;
	padding: 7px 12px;
	background: var(--fg-color, #fff);
	border-bottom: 1px solid var(--border-color, #e2e8f0);
	font-size: 12.5px;
}
.pra-list .pra-active-filters::-webkit-scrollbar { display: none; }
.pra-list .pra-af-title { flex: 0 0 auto; white-space: nowrap; color: #5c6873; font-weight: 600; margin-right: 1px; }
.pra-list .pra-af-chip {
	flex: 0 0 auto; white-space: nowrap;
	display: inline-flex; align-items: center; gap: 4px; padding: 2px 9px;
	border-radius: 14px; font-size: 12px; font-weight: 600;
	background: #e8f3fe; color: #1665b8; border: 1px solid #b6d8fb;
	line-height: 1.3; cursor: pointer;
}
.pra-list .pra-af-chip.pra-af-danger { background: #fdecec; color: #b91c1c; border-color: #f5bcbc; }
.pra-list .pra-af-chip.pra-af-all { background: #f3f4f6; color: #4b5563; border-color: #d1d5db; cursor: default; }
.pra-list .pra-af-x { font-weight: 700; opacity: .75; margin-left: 1px; }
.pra-list .pra-af-clear {
	flex: 0 0 auto; white-space: nowrap;
	padding: 2px 8px; border-radius: 12px; font-size: 12px;
	background: #fff; color: #5c6873; border: 1px solid #d1d8dd; cursor: pointer;
}
@media (max-width: 767px) {
	.pra-list .pra-list-state-bar { padding: 6px 10px; gap: 5px; }
	.pra-list .pra-active-filters { padding: 6px 8px; gap: 4px; font-size: 11.5px; }
	.pra-list .pra-af-chip { padding: 2px 8px; font-size: 11.5px; }
	.pra-list .pra-af-clear { padding: 2px 7px; font-size: 11.5px; }
	.pra-list .list-row-head { display: none !important; }
	.pra-list .frappe-list .result { background: #f4f6f8; padding: 6px 8px; }
	.pra-list .list-row-container { border: none !important; background: transparent !important; margin-bottom: 8px; }
	.pra-list .list-row {
		display: block !important; height: auto !important; min-height: 0 !important;
		padding: 9px 11px !important; border: 1px solid #e2e8f0 !important;
		border-radius: 10px !important; background: #fff !important;
		box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04) !important;
	}
	.pra-list .list-row .level-left {
		display: grid !important;
		grid-template-columns: auto minmax(105px, auto) minmax(0, 1fr) auto !important;
		align-items: center !important;
		gap: 5px 6px !important;
		width: 100% !important;
		min-width: 0 !important;
	}
	.pra-list .list-row .level-right { display: none !important; }
	.pra-list .list-row .level-left .mobile-layout { display: contents !important; }
	.pra-list .list-row .level-left .mobile-layout::after { content: none !important; display: none !important; }
	.pra-list .list-row .list-row-col,
	.pra-list .list-row .list-row-col[data-fieldname] {
		display: none !important; margin: 0 !important; padding: 0 !important;
		width: auto !important; flex: none !important; min-width: 0 !important; max-width: 100% !important;
		overflow: hidden !important; text-overflow: ellipsis !important; white-space: nowrap !important;
	}
	.pra-list .list-row .list-row-col.list-subject,
	.pra-list .list-row .list-row-col.list-subject[data-fieldname] {
		display: contents !important;
	}
	.pra-list .list-row .list-row-col.list-subject > *:not(.select-like):not(.level-item) {
		display: none !important;
	}
	.pra-list .list-row .list-row-col.list-subject > .select-like {
		display: inline-flex !important; grid-row: 1; grid-column: 1;
		align-items: center !important; justify-content: center !important;
		margin: 0 !important; padding: 0 !important;
	}
	.pra-list .list-row .list-row-col.list-subject > .level-item:not(.select-like) {
		display: block !important; grid-row: 2; grid-column: 1 / 3; justify-self: start !important;
		margin: 0 !important; max-width: 125px !important;
		overflow: hidden !important; text-overflow: ellipsis !important; white-space: nowrap !important;
		font-size: 12px !important; font-weight: 600 !important; color: #1e293b !important;
	}
	.pra-list .list-row .list-row-col.list-subject > .level-item:not(.select-like) * {
		font-size: 12px !important; font-weight: 600 !important; color: #1e293b !important;
	}
	.pra-list .list-row .list-row-col[data-fieldname="name"] {
		display: flex !important; grid-row: 1; grid-column: 2; justify-self: start !important;
		align-items: center !important; width: auto !important;
		flex: none !important; min-width: 0 !important; max-width: 100% !important;
	}
	.pra-list .list-row .list-row-col[data-fieldname="name"] * {
		font-size: 12.5px !important; font-weight: 700 !important; line-height: 1.25 !important; color: #111827 !important;
	}
	.pra-list .list-row .list-row-col[data-fieldname="submitted_by"] {
		display: block !important; grid-row: 1; grid-column: 3; justify-self: center !important; text-align: center !important;
		font-size: 11.5px !important; color: #475569 !important;
	}
	.pra-list .list-row .list-row-col[data-fieldname="status_field"] {
		display: inline-flex !important; grid-row: 1; grid-column: 4; justify-self: end !important;
		align-items: center !important; justify-content: flex-end !important;
	}
	.pra-list .list-row .list-row-col[data-fieldname="customer"] {
		display: block !important; grid-row: 2; grid-column: 3; justify-self: center !important; text-align: center !important;
		font-size: 12px !important; color: #475569 !important;
	}
	.pra-list .list-row .list-row-col[data-fieldname="unit_price"] {
		display: inline-flex !important; grid-row: 2; grid-column: 4; justify-self: end !important;
		align-items: center !important; justify-content: flex-end !important;
		font-size: 12px !important; font-weight: 700 !important; color: #0f766e !important;
		font-variant-numeric: tabular-nums;
	}
	.pra-list .list-row .list-row-col[data-fieldname="effective_date"] {
		display: block !important; grid-row: 3; grid-column: 1 / 3; justify-self: start !important;
		font-size: 11px !important; color: #64748b !important; white-space: nowrap !important;
		font-variant-numeric: tabular-nums;
	}
	.pra-list .list-row .list-row-col[data-fieldname="stage_process"] {
		display: block !important; grid-row: 3; grid-column: 3; justify-self: center !important; text-align: center !important;
		font-size: 11.5px !important; color: #475569 !important;
	}
	.pra-list .list-row .list-row-col[data-fieldname="production_order"] {
		display: inline-flex !important; grid-row: 3; grid-column: 4; justify-self: end !important;
		align-items: center !important; justify-content: flex-end !important;
		font-size: 11px !important; color: #64748b !important; font-weight: 600 !important;
	}
}
@media (max-width: 390px) {
	.pra-list .list-row { padding: 8px 9px !important; }
	.pra-list .list-row .level-left { gap: 4px 5px !important; grid-template-columns: auto minmax(98px, auto) minmax(0, 1fr) auto !important; }
	.pra-list .list-row .list-row-col[data-fieldname="name"] * { font-size: 11.5px !important; }
	.pra-list .list-row .list-row-col[data-fieldname="submitted_by"] { font-size: 11px !important; }
	.pra-list .list-row .list-row-col[data-fieldname="status_field"] .indicator-pill { font-size: 10.5px !important; padding: 2px 6px !important; }
	.pra-list .list-row .list-row-col.list-subject > .level-item:not(.select-like),
	.pra-list .list-row .list-row-col.list-subject > .level-item:not(.select-like) * { max-width: 110px !important; font-size: 11.5px !important; }
	.pra-list .list-row .list-row-col[data-fieldname="customer"] { font-size: 11.5px !important; }
	.pra-list .list-row .list-row-col[data-fieldname="unit_price"] { font-size: 11.5px !important; }
	.pra-list .list-row .list-row-col[data-fieldname="effective_date"],
	.pra-list .list-row .list-row-col[data-fieldname="production_order"] { font-size: 10.5px !important; }
}
	.pra-list .pra-list-quick-bar {
		display: flex; flex-wrap: nowrap; gap: 6px; align-items: center;
		overflow-x: auto; -webkit-overflow-scrolling: touch; scrollbar-width: none;
		padding: 7px 12px; background: var(--fg-color, #fff);
		border-bottom: 1px solid var(--border-color, #e2e8f0);
	}
	.pra-list .pra-list-quick-bar::-webkit-scrollbar { display: none; }
	.pra-list .pra-qb-btn {
		flex: 0 0 auto; min-height: 28px; max-width: 240px; padding: 2px 11px;
		font-size: 12.5px; font-weight: 600; border-radius: 14px;
		border: 1px solid #d1d8dd; background: #f8fafc; color: #36414c;
		cursor: pointer; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
	}
	.pra-list .pra-qb-btn.active { background: #2490ef; border-color: #2490ef; color: #fff; }
	.pra-list .pra-qb-sep { flex: 0 0 auto; width: 1px; height: 18px; background: #e2e8f0; margin: 0 2px; }
	@media (max-width: 767px) {
		.pra-list .pra-list-quick-bar { padding: 6px 8px; gap: 4px; }
		.pra-list .pra-qb-btn { font-size: 11.5px; padding: 2px 7px; min-height: 26px; max-width: 140px; }
	}
	`).appendTo("head");
}

function getCurrentStateFilter(listview) {
	const filters = (listview.filter_area && listview.filter_area.get()) || [];
	const match = filters.find((f) => f && f[1] === "workflow_state" && f[2] === "=");
	return match ? match[3] || "" : "";
}

function renderStateBar(listview, toggleStateFilter) {
	const $target = listview.$frappe_list;
	if (!$target || !$target.length) return;
	let $bar = $target.find(".pra-list-state-bar");
	if (!$bar.length) {
		$bar = $('<div class="pra-list-state-bar"></div>').prependTo($target);
	}
	const active = getCurrentStateFilter(listview);
	const items = [
		["", __("全部")],
		["已提交", __("已提交")],
		["已批准", __("已批准")],
		["已退回", __("已退回")],
		["草稿", __("草稿")],
	];
	$bar.empty();
	items.forEach(([val, label]) => {
		const isActive = active === val;
		$('<button type="button" class="pra-list-state-btn"></button>')
			.toggleClass("active", isActive)
			.text(label)
			.on("click", () => toggleStateFilter(val || null))
			.appendTo($bar);
	});
}

function renderQuickBar(listview, toggleFieldFilter) {
	const $host = listview.$frappe_list;
	if (!$host || !$host.length) return;
	let $bar = $host.find(".pra-list-quick-bar");
	const $stateBar = $host.find(".pra-list-state-bar");
	if (!$bar.length) {
		$bar = $('<div class="pra-list-quick-bar"></div>');
		if ($stateBar.length) $bar.insertAfter($stateBar);
		else $bar.prependTo($host);
	} else if ($stateBar.length && !$bar.prev().is($stateBar)) {
		$bar.insertAfter($stateBar);
	}
	const fs = (listview.filter_area && listview.filter_area.get()) || [];
	const pick = (field) => {
		const hit = fs.find((f) => f && f[1] === field && f[2] === "=");
		return hit ? hit[3] || "" : "";
	};
	const proc = pick("stage_process");
	const style = pick("style_no");
	$bar.empty();
	const mk = (label, active, handler) =>
		$('<button type="button" class="pra-qb-btn"></button>')
			.toggleClass("active", !!active)
			.text(label)
			.attr("title", label)
			.on("click", handler);
	mk(__("全部工序"), !proc, () => toggleFieldFilter("stage_process", "")).appendTo($bar);
	["织机", "缝盘", "后整"].forEach((p) => {
		mk(p, proc === p, () => toggleFieldFilter("stage_process", proc === p ? "" : p)).appendTo($bar);
	});
	$('<span class="pra-qb-sep"></span>').appendTo($bar);
	if (style) {
		mk(__("客款号") + ": " + style + " ✕", true, () => toggleFieldFilter("style_no", "")).appendTo($bar);
	} else {
		mk(__("客款号"), false, () => openStylePicker(toggleFieldFilter, style)).appendTo($bar);
	}
}

function openStylePicker(toggleFieldFilter, current) {
	frappe.xcall(PRA_FILTER_ENDPOINT).then((res) => {
		const rows = (res && res.styles) || [];
		const dlg = new frappe.ui.Dialog({
			title: __("按客款号筛选 Filter by style"),
			size: "large",
			fields: [
				{ fieldtype: "Data", fieldname: "q", label: __("搜索客款号 Search style") },
				{ fieldtype: "HTML", fieldname: "body" },
			],
		});
		const render = (kw) => {
			const q = (kw || "").trim().toLowerCase();
			const list = q ? rows.filter((r) => String(r.value).toLowerCase().includes(q)) : rows;
			const $box = $('<div style="display:flex;flex-wrap:wrap;gap:8px;max-height:58vh;overflow:auto;padding:4px 0"></div>');
			$box.append(
				$('<button type="button" class="btn btn-sm btn-default"></button>')
					.text(__("全部客款号") + (res && res.total ? " · " + res.total : ""))
					.on("click", () => { dlg.hide(); toggleFieldFilter("style_no", ""); })
			);
			if (!list.length) {
				$box.append($('<div class="text-muted" style="padding:6px 2px"></div>').text(__("没有匹配的客款号")));
			}
			list.slice(0, 400).forEach((r) => {
				const active = current === r.value;
				$box.append(
					$('<button type="button" class="btn btn-sm"></button>')
						.addClass(active ? "btn-primary" : "btn-default")
						.text(r.value + (r.n ? " · " + r.n : ""))
						.on("click", () => { dlg.hide(); toggleFieldFilter("style_no", r.value); })
				);
			});
			dlg.fields_dict.body.$wrapper.empty().append($box);
		};
		dlg.fields_dict.q.$input.on("input", (e) => render(e.target.value));
		dlg.$wrapper.one("hidden.bs.modal", () => dlg.$wrapper.remove());
		render("");
		dlg.show();
	});
}

function formatActiveFilterChip(f) {
	const field = f[1];
	const val = f[3];
	if (field === "effective_date" && f[2] === "Timespan") {
		const spanMap = {
			today: __("今天"),
			"this week": __("本周"),
			"this month": __("本月"),
		};
		return spanMap[val] || String(val || __("生效日期"));
	}
	if (field === "owner" || field === "submitted_by") {
		return resolveSupervisorName(val) || val;
	}
	const displayVal = Array.isArray(val) ? val.join(", ") : (val == null ? "" : String(val));
	if (displayVal) return displayVal;
	const df = frappe.meta && frappe.meta.get_docfield("Style Piece Rate Approval", field);
	return (df && __(df.label)) || field;
}

function renderActiveFilterSummary(listview, applyFilters) {
	const $host = listview.$frappe_list;
	if (!$host || !$host.length) return;
	let $bar = $host.find(".pra-active-filters");
	const $quickBar = $host.find(".pra-list-quick-bar");
	const $stateBar = $host.find(".pra-list-state-bar");
	const $anchor = $quickBar.length ? $quickBar : $stateBar;
	if (!$bar.length) {
		$bar = $('<div class="pra-active-filters"></div>');
		if ($anchor.length) $bar.insertAfter($anchor);
		else $bar.prependTo($host);
	} else if ($anchor.length && !$bar.prev().is($anchor)) {
		$bar.insertAfter($anchor);
	}
	const fs = (listview.filter_area && listview.filter_area.get()) || [];
	$bar.empty();
	$('<span class="pra-af-title"></span>').text(__("已选：")).appendTo($bar);

	if (!fs.length) {
		$('<span class="pra-af-chip pra-af-all"></span>').text(__("全部")).appendTo($bar);
		return;
	}

	fs.forEach((f) => {
		if (!f) return;
		const isPending = f[1] === "workflow_state" && f[3] === "已提交";
		const $chip = $('<button type="button" class="pra-af-chip"></button>');
		if (isPending) $chip.addClass("pra-af-danger");
		$chip.append($("<span></span>").text(formatActiveFilterChip(f)));
		$chip.append($('<span class="pra-af-x">×</span>'));
		$chip.on("click", () => applyFilters(fs.filter((other) => other !== f)));
		$bar.append($chip);
	});

	$('<button type="button" class="pra-af-clear"></button>')
		.text(__("清空"))
		.on("click", () => applyFilters([]))
		.appendTo($bar);
}

frappe.listview_settings["Style Piece Rate Approval"] = {
	has_indicator_for_draft: true,
	add_fields: [
		"workflow_state",
		"docstatus",
		"stage_process",
		"work_mode",
		"supplier",
		"style_no",
		"customer",
		"production_order",
		"unit_price",
		"currency",
		"rate_uom",
		"effective_date",
		"submitted_on",
		"creation",
		"version_no",
		"submitted_by",
		"owner",
	],

	get_indicator(doc) {
		const state = doc.workflow_state || (doc.docstatus === 1 ? "已批准" : "草稿");
		const cfg = PRA_STATE_INDICATORS[state] || [state, "gray"];
		return [__(cfg[0]), cfg[1], `workflow_state,=,${state}`];
	},

	formatters: {
		name(value) {
			if (!value) return "";
			const slug = frappe.router ? frappe.router.slug("Style Piece Rate Approval") : "style-piece-rate-approval";
			const esc = frappe.utils.escape_html(value);
			return `<a class="ellipsis pra-id-link" href="/desk/${slug}/${encodeURIComponent(value)}" data-name="${esc}">${esc}</a>`;
		},
		submitted_by(value, df, doc) {
			const email = value || (doc && doc.owner) || "";
			return frappe.utils.escape_html(resolveSupervisorName(email));
		},
		unit_price(value, df, doc) {
			const num = Number(value);
			if (value == null || value === "" || Number.isNaN(num)) return "";
			const cur = (doc && doc.currency) || "";
			const sym = cur === "USD" ? "$" : (cur ? cur + " " : "");
			const uom = (doc && doc.rate_uom) ? "/" + String(doc.rate_uom).replace(/（.*）/, "") : "";
			return frappe.utils.escape_html(`${sym}${num.toFixed(2)}${uom}`);
		},
		effective_date(value, df, doc) {
			const dateStr = value ? (frappe.datetime.str_to_user(value) || "") : "";
			const tsRaw = (doc && (doc.submitted_on || doc.creation)) || "";
			const tsStr = tsRaw ? (frappe.datetime.str_to_user(tsRaw) || "").replace(/(:\d{2}):\d{2}$/, "$1") : "";
			const m = tsStr.match(/(\d{1,2}:\d{2})$/);
			if (dateStr && m) return `${dateStr} ${m[1]}`;
			return tsStr || dateStr;
		},
		stage_process(value, df, doc) {
			if (!value) return "";
			const mode = doc && doc.work_mode ? ` · ${doc.work_mode}` : "";
			const sup = doc && doc.work_mode === "外发" && doc.supplier ? ` (${doc.supplier})` : "";
			return frappe.utils.escape_html(`${value}${mode}${sup}`);
		},
		production_order(value, df, doc) {
			if (!value) return "";
			const ver = doc && doc.version_no ? ` · v${doc.version_no}` : "";
			return frappe.utils.escape_html(`${value}${ver}`);
		},
	},

	onload(listview) {
		injectPieceRateListStyles();
		listview.page.wrapper.addClass("pra-list");
		if (listview.$result && !listview.__pra_id_click_bound) {
			listview.__pra_id_click_bound = true;
			listview.$result.on("click", ".pra-id-link", (e) => {
				e.preventDefault();
				e.stopPropagation();
				const docname = $(e.currentTarget).attr("data-name");
				if (docname) frappe.set_route("Form", "Style Piece Rate Approval", docname);
			});
		}

		function setFilterBtnVisual(pair, text, variant) {
			if (!pair) return;
			const $btn = pair.btn;
			const $menu = pair.menu;
			if ($btn && $btn.length) {
				const $lbl = $btn.find(".es-button__label");
				if ($lbl.length) $lbl.text(text);
				else $btn.text(text);
				if (variant === "danger") {
					$btn.attr("data-variant", "solid").attr("data-theme", "red")
						.addClass("btn-danger").removeClass("btn-default btn-primary");
				} else if (variant === "primary") {
					$btn.attr("data-variant", "solid").removeAttr("data-theme")
						.addClass("btn-primary").removeClass("btn-default btn-danger");
				} else {
					$btn.removeAttr("data-variant").removeAttr("data-theme")
						.addClass("btn-default").removeClass("btn-primary btn-danger");
				}
			}
			if ($menu && $menu.length) {
				const $mlbl = $menu.find(".menu-item-label");
				if ($mlbl.length) $mlbl.text(text);
				else $menu.text(text);
			}
		}

		function addFilterButton(label, handler) {
			const $btn = listview.page.add_button(label, handler);
			const $menu = listview.page.menu ? listview.page.menu.find("a").last() : $();
			return { btn: $btn, menu: $menu };
		}

		function activeFilterVal(fieldname, operator) {
			const fs = (listview.filter_area && listview.filter_area.get()) || [];
			const hit = fs.find((f) => f && f[1] === fieldname && (!operator || f[2] === operator));
			return hit ? hit[3] || "" : "";
		}

		const applyFilters = (keep) => {
			Promise.resolve(listview.filter_area.clear(false))
				.then(() => (keep.length ? listview.filter_area.set(keep) : null))
				.then(() => {
					listview.refresh();
					syncFilterButtons();
				});
		};

		const applyStateFilter = (state) => {
			const keep = (listview.filter_area.get() || []).filter((f) => f && f[1] !== "workflow_state");
			if (state) keep.push(["Style Piece Rate Approval", "workflow_state", "=", state]);
			applyFilters(keep);
		};
		listview.__praApplyStateFilter = applyStateFilter;

		const toggleFieldFilter = (fieldname, value) => {
			const keep = (listview.filter_area.get() || []).filter((f) => f && f[1] !== fieldname);
			if (value) keep.push(["Style Piece Rate Approval", fieldname, "=", value]);
			applyFilters(keep);
		};
		listview.__praToggleFieldFilter = toggleFieldFilter;

		const toggleTimespan = (span) => {
			const fs = listview.filter_area.get() || [];
			const same = fs.some((f) => f && f[1] === "effective_date" && f[2] === "Timespan" && f[3] === span);
			const keep = fs.filter((f) => f && f[1] !== "effective_date");
			if (!same) keep.push(["Style Piece Rate Approval", "effective_date", "Timespan", span]);
			applyFilters(keep);
		};

		function makeOptionBtn(label, sub, isActive, onClick) {
			const $b = $('<button type="button" class="btn"></button>')
				.addClass(isActive ? "btn-primary" : "btn-default")
				.css({ margin: "6px", "min-height": "62px", "min-width": "150px", "text-align": "left", "font-size": "15px" });
			if (isActive) $b.attr("data-variant", "solid");
			$b.append($('<div style="font-weight:600"></div>').text(isActive ? label + " ✓" : label));
			if (sub) $b.append($('<div style="font-size:11px;opacity:.85"></div>').text(sub));
			$b.on("click", onClick);
			return $b;
		}

		const btnToday = addFilterButton(__("今天 Today"), () => toggleTimespan("today"));
		const btnWeek = addFilterButton(__("本周 This Week"), () => toggleTimespan("this week"));
		const btnMonth = addFilterButton(__("本月 This Month"), () => toggleTimespan("this month"));
		const btnAll = addFilterButton(__("全部 All"), () => applyFilters([]));
		const btnPending = addFilterButton(__("待审批 Pending"), () => {
			const cur = activeFilterVal("workflow_state", "=");
			applyStateFilter(cur === "已提交" ? null : "已提交");
		});

		const btnProc = addFilterButton(__("工序 Process"), () => {
			const cur = activeFilterVal("stage_process", "=");
			frappe.xcall(PRA_FILTER_ENDPOINT).then((res) => {
				if (res && res.user_names) window.__praUserNames = Object.assign(window.__praUserNames || {}, res.user_names);
				const rows = (res && res.processes) || [];
				const dlg = new frappe.ui.Dialog({
					title: __("按工序筛选 Filter by process"),
					fields: [{ fieldtype: "HTML", fieldname: "body" }],
				});
				const $box = $('<div style="display:flex;flex-wrap:wrap"></div>');
				$box.append(makeOptionBtn(
					__("全部工序 All processes"),
					(res && res.total ? res.total + " " + __("条") : ""),
					!cur,
					() => { dlg.hide(); toggleFieldFilter("stage_process", ""); }
				));
				rows.forEach((r) => {
					if (!r.value) return;
					$box.append(makeOptionBtn(
						r.value,
						r.n + " " + __("条"),
						cur === r.value,
						() => { dlg.hide(); toggleFieldFilter("stage_process", r.value); }
					));
				});
				dlg.fields_dict.body.$wrapper.append($box);
				dlg.$wrapper.one("hidden.bs.modal", () => dlg.$wrapper.remove());
				dlg.show();
			});
		});

		const btnSup = addFilterButton(__("主管 Supervisor"), () => {
			const cur = activeFilterVal("owner", "=");
			frappe.xcall(PRA_FILTER_ENDPOINT).then((res) => {
				if (res && res.user_names) window.__praUserNames = Object.assign(window.__praUserNames || {}, res.user_names);
				const rows = (res && res.supervisors) || [];
				const dlg = new frappe.ui.Dialog({
					title: __("按主管筛选 Filter by supervisor"),
					fields: [{ fieldtype: "HTML", fieldname: "body" }],
				});
				const $box = $('<div style="display:flex;flex-wrap:wrap"></div>');
				$box.append(makeOptionBtn(
					__("全部主管 All supervisors"),
					(res && res.total ? res.total + " " + __("条") : ""),
					!cur,
					() => { dlg.hide(); toggleFieldFilter("owner", ""); }
				));
				rows.forEach((r) => {
					if (!r.value) return;
					$box.append(makeOptionBtn(
						r.label || r.value,
						r.n + " " + __("条"),
						cur === r.value,
						() => { dlg.hide(); toggleFieldFilter("owner", r.value); }
					));
				});
				dlg.fields_dict.body.$wrapper.append($box);
				dlg.$wrapper.one("hidden.bs.modal", () => dlg.$wrapper.remove());
				dlg.show();
			});
		});

		const btnSubmitter = addFilterButton(__("提交人 Submitter"), () => {
			const cur = activeFilterVal("submitted_by", "=");
			frappe.xcall(PRA_FILTER_ENDPOINT).then((res) => {
				if (res && res.user_names) window.__praUserNames = Object.assign(window.__praUserNames || {}, res.user_names);
				const rows = (res && res.submitters) || [];
				const todayTotal = (res && res.submitter_today_total) || 0;
				const dlg = new frappe.ui.Dialog({
					title: __("按提交人筛选 Filter by submitter"),
					fields: [{ fieldtype: "HTML", fieldname: "body" }],
				});
				const $box = $('<div style="display:flex;flex-wrap:wrap"></div>');
				$box.append(makeOptionBtn(
					__("全部提交人 All submitters"),
					__("今日 {0} 单 · 共 {1} 条", [todayTotal, (res && res.total) || 0]),
					!cur,
					() => { dlg.hide(); toggleFieldFilter("submitted_by", ""); }
				));
				rows.forEach((r) => {
					if (!r.value) return;
					$box.append(makeOptionBtn(
						r.label || r.value,
						__("今日 {0} 单 · 共 {1} 条", [r.today || 0, r.n || 0]),
						cur === r.value,
						() => { dlg.hide(); toggleFieldFilter("submitted_by", r.value); }
					));
				});
				if (!rows.length) {
					$box.append($('<div class="text-muted" style="padding:6px 2px"></div>').text(__("暂无提交记录")));
				}
				dlg.fields_dict.body.$wrapper.append($box);
				dlg.$wrapper.one("hidden.bs.modal", () => dlg.$wrapper.remove());
				dlg.show();
			});
		});

		const btnCust = addFilterButton(__("客户 Customer"), () => {
			const cur = activeFilterVal("customer", "=");
			frappe.xcall(PRA_FILTER_ENDPOINT).then((res) => {
				if (res && res.user_names) window.__praUserNames = Object.assign(window.__praUserNames || {}, res.user_names);
				const rows = (res && res.customers) || [];
				const dlg = new frappe.ui.Dialog({
					title: __("按客户筛选 Filter by customer"),
					fields: [{ fieldtype: "HTML", fieldname: "body" }],
				});
				const $box = $('<div style="display:flex;flex-wrap:wrap"></div>');
				$box.append(makeOptionBtn(
					__("全部客户 All customers"),
					(res && res.total ? res.total + " " + __("条") : ""),
					!cur,
					() => { dlg.hide(); toggleFieldFilter("customer", ""); }
				));
				rows.forEach((r) => {
					if (!r.value) return;
					$box.append(makeOptionBtn(
						r.value,
						r.n + " " + __("条"),
						cur === r.value,
						() => { dlg.hide(); toggleFieldFilter("customer", r.value); }
					));
				});
				dlg.fields_dict.body.$wrapper.append($box);
				dlg.$wrapper.one("hidden.bs.modal", () => dlg.$wrapper.remove());
				dlg.show();
			});
		});

		function syncFilterButtons() {
			const fs = (listview.filter_area && listview.filter_area.get()) || [];
			const span = activeFilterVal("effective_date", "Timespan");
			const state = activeFilterVal("workflow_state", "=");
			const proc = activeFilterVal("stage_process", "=");
			const sup = activeFilterVal("owner", "=");
			const submitter = activeFilterVal("submitted_by", "=");
			const customer = activeFilterVal("customer", "=");
			const isAll = fs.length === 0;

			setFilterBtnVisual(btnToday, span === "today" ? __("今天 Today") + " ✓" : __("今天 Today"), span === "today" ? "primary" : "default");
			setFilterBtnVisual(btnWeek, span === "this week" ? __("本周 This Week") + " ✓" : __("本周 This Week"), span === "this week" ? "primary" : "default");
			setFilterBtnVisual(btnMonth, span === "this month" ? __("本月 This Month") + " ✓" : __("本月 This Month"), span === "this month" ? "primary" : "default");
			setFilterBtnVisual(btnAll, isAll ? __("全部 All") + " ✓" : __("全部 All"), isAll ? "primary" : "default");
			setFilterBtnVisual(btnPending, state === "已提交" ? __("待审批 Pending") + " ✓" : __("待审批 Pending"), state === "已提交" ? "danger" : "default");
			setFilterBtnVisual(btnProc, proc ? __("工序") + ": " + proc + " ✓" : __("工序 Process"), proc ? "primary" : "default");
			setFilterBtnVisual(btnSup, sup ? __("主管") + ": " + resolveSupervisorName(sup) + " ✓" : __("主管 Supervisor"), sup ? "primary" : "default");
			setFilterBtnVisual(btnSubmitter, submitter ? __("提交人") + ": " + resolveSupervisorName(submitter) + " ✓" : __("提交人 Submitter"), submitter ? "primary" : "default");
			setFilterBtnVisual(btnCust, customer ? __("客户") + ": " + customer + " ✓" : __("客户 Customer"), customer ? "primary" : "default");
			renderStateBar(listview, applyStateFilter);
			renderQuickBar(listview, toggleFieldFilter);
			renderActiveFilterSummary(listview, applyFilters);
		}
		listview.__praSyncFilterButtons = syncFilterButtons;

		if (!listview.__pra_sync_hooked) {
			listview.__pra_sync_hooked = true;
			const orig_refresh = listview.refresh.bind(listview);
			listview.refresh = function () {
				syncFilterButtons();
				return orig_refresh.apply(this, arguments);
			};
		}

		frappe.xcall(PRA_FILTER_ENDPOINT).then((res) => {
			if (res && res.user_names) {
				window.__praUserNames = Object.assign(window.__praUserNames || {}, res.user_names);
				syncFilterButtons();
			}
		}).catch(() => {});

		const is_manager = frappe.user.has_role("Piece Rate Manager");
		const is_supervisor =
			frappe.user.has_role("Piece Rate Knitting Supervisor") ||
			frappe.user.has_role("Piece Rate Linking Supervisor") ||
			frappe.user.has_role("Piece Rate Finishing Supervisor");

		if (
			frappe.session.user !== "Administrator" &&
			is_manager &&
			!is_supervisor &&
			!(listview.filter_area.get() || []).length
		) {
			applyStateFilter("已提交");
		} else {
			syncFilterButtons();
			setTimeout(syncFilterButtons, 120);
		}
	},

	refresh(listview) {
		injectPieceRateListStyles();
		listview.page.wrapper.addClass("pra-list");
		if (listview.__praSyncFilterButtons) {
			listview.__praSyncFilterButtons();
		} else if (listview.__praApplyStateFilter) {
			renderStateBar(listview, listview.__praApplyStateFilter);
			if (listview.__praToggleFieldFilter) renderQuickBar(listview, listview.__praToggleFieldFilter);
		}
	},
};
