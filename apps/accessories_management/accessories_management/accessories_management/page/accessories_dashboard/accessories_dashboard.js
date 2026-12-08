frappe.pages["accessories-dashboard"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("辅料仓库 2D 看板"),
		single_column: true,
	});

	const UI = () => window.AccessoriesUI;
	UI().injectCommonStyles();

	if (!document.getElementById("acc-dash-css")) {
		$("<style id='acc-dash-css'>").html(`
.acc-dash { display: flex; flex-direction: column; gap: 14px; padding: 10px 4px 24px; }
.acc-kpi-grid { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 10px; }
.acc-kpi-card { border: 1px solid #cbd5e1; border-radius: 12px; background: #fff; padding: 12px 14px; cursor: pointer; transition: transform 0.12s, box-shadow 0.12s; }
.acc-kpi-card:hover { transform: translateY(-1px); box-shadow: 0 4px 12px rgba(15,23,42,0.08); }
.acc-kpi-lbl { font-size: 12.5px; color: #475569; font-weight: 600; }
.acc-kpi-val { font-size: 26px; font-weight: 800; margin-top: 4px; font-variant-numeric: tabular-nums; }
.acc-filter-bar { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; background: #fff; border: 1px solid #cbd5e1; border-radius: 12px; padding: 12px; }
.acc-map-bin { border: 1px solid #cbd5e1; border-radius: 8px; padding: 6px 8px; background: #fff; cursor: pointer; min-height: 36px; display: flex; flex-direction: column; gap: 4px; width: 100%; }
.acc-map-bin.has-items { background: #f0fdf4; border-color: #86efac; }
.acc-map-bin:hover { border-color: #2563eb; box-shadow: 0 0 0 2px rgba(37,99,235,0.12); }
.acc-map-item { font-size: 11px; background: #fff; border: 1px solid #dcfce7; border-radius: 6px; padding: 3px 5px; line-height: 1.3; min-width: 0; }
.acc-mi-row { display: flex; align-items: baseline; gap: 4px; min-width: 0; white-space: nowrap; }
/* 款号按内容宽度显示，最多占 65%；客户名用剩下的空间。两者过长都省略尾部。 */
.acc-mi-cust { flex: 1 1 0; min-width: 0; overflow: hidden; text-overflow: ellipsis; color: #334155; }
.acc-mi-style { flex: 0 0 auto; max-width: 65%; overflow: hidden; text-overflow: ellipsis; font-weight: 800; color: #0f172a; }
.acc-mi-type { flex: 1 1 auto; min-width: 0; overflow: hidden; text-overflow: ellipsis; color: #475569; }
.acc-mi-qty { flex: 0 0 auto; font-weight: 800; color: #0f172a; font-variant-numeric: tabular-nums; }
.acc-mi-uom { font-size: 9px; font-weight: 600; color: #64748b; margin-left: 1px; }
.acc-mi-date { align-items: center; color: #475569; font-variant-numeric: tabular-nums; }
.acc-mi-dot { flex: 0 0 auto; width: 7px; height: 7px; border-radius: 50%; display: inline-block; }
.acc-mi-dot.age-old { background: #dc2626; }
.acc-mi-dot.age-mid { background: #eab308; }
.acc-mi-dot.age-new { background: #16a34a; }
.acc-mi-dot.age-none { background: #cbd5e1; }
.acc-rec-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.acc-rec-table th, .acc-rec-table td { padding: 8px 10px; border-bottom: 1px solid #e2e8f0; text-align: left; }
.acc-rec-table th { background: #f8fafc; font-weight: 700; color: #334155; }
.acc-rec-cards { display: none; flex-direction: column; gap: 8px; }
@media (max-width: 991px) {
	.acc-kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
	.acc-filter-bar { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 767px) {
	.acc-kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
	.acc-kpi-val { font-size: 22px; }
	.acc-filter-bar { grid-template-columns: 1fr; }
	.acc-rec-table-wrap { display: none; }
	.acc-rec-cards { display: flex; }
}
		`).appendTo("head");
	}

	const $root = $('<div class="acc-dash"></div>').appendTo(page.body);
	const state = {
		customer: "",
		style_no: (frappe.route_options && frappe.route_options.style_no) || "",
		accessory_type: "",
		state_filter: "in_production",
		shelf_zone: "ALL",
		shelf_query: "",
		data: null,
	};
	if (frappe.route_options && frappe.route_options.style_no) {
		delete frappe.route_options.style_no;
	}

	page.set_primary_action(__("+ 辅料接收"), () => frappe.new_doc("Accessory Receipt"));
	page.add_inner_button(__("+ 辅料出库"), () => frappe.new_doc("Accessory Issue"));
	page.add_inner_button(__("+ 辅料退回"), () => frappe.new_doc("Accessory Return"));
	page.add_inner_button(__("辅料卡列表"), () => frappe.set_route("List", "Accessory Trim Card"));
	page.add_inner_button(__("刷新"), () => loadDashboard());

	function openBinModal(bin) {
		const items = bin.items || [];
		const dlg = new frappe.ui.Dialog({
			title: __("货架位 {0}（{1}）", [bin.location_code, bin.zone || ""]),
			size: "large",
			fields: [{ fieldtype: "HTML", fieldname: "body" }],
		});
		let html = "";
		if (!items.length) {
			html = '<div style="padding:12px;color:#64748b;">当前筛选条件下该货位暂无在库辅料。</div>';
		} else {
			html = '<div style="display:flex;flex-direction:column;gap:8px;">';
			items.forEach((it) => {
				html += '<div style="border:1px solid #cbd5e1;border-radius:10px;padding:10px;background:#f8fafc;display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;">';
				html += '<div><b>' + UI().escapeHtml(it.style_no || it.production_order) + " · " + UI().escapeHtml(it.accessory_type) + "</b> " + UI().statusPill(it.lifecycle_status);
				html += '<div style="font-size:12px;color:#475569;margin-top:2px;">客户：' + UI().escapeHtml(it.customer || "-") + " · 来料日期：" + UI().escapeHtml(it.receipt_date || "-") + " · <strong>在库：" + Number(it.current_stock_qty || 0) + " " + UI().escapeHtml(it.uom || "PCS") + "</strong></div></div>";
				html += '<div style="display:flex;gap:6px;"><a class="btn btn-xs btn-default" href="/desk/accessory-record/' + encodeURIComponent(it.name) + '">记录详情</a>';
				html += '<button type="button" class="btn btn-xs btn-primary" data-bin-issue="' + UI().escapeHtml(it.production_order) + '">出库</button></div></div>';
			});
			html += "</div>";
		}
		dlg.fields_dict.body.$wrapper.html(html);
		dlg.fields_dict.body.$wrapper.find("[data-bin-issue]").on("click", function () {
			const po = $(this).attr("data-bin-issue");
			dlg.hide();
			frappe.new_doc("Accessory Issue", { production_order: po });
		});
		dlg.onhide = () => setTimeout(() => dlg.$wrapper && dlg.$wrapper.remove(), 250);
		dlg.show();
	}

	function openUncompletedLabelModal(orders) {
		const dlg = new frappe.ui.Dialog({
			title: __("车唛工序未完工款号 ({0})", [(orders || []).length]),
			size: "large",
			fields: [{ fieldtype: "HTML", fieldname: "body" }],
		});
		let html = '<div style="max-height:60vh;overflow:auto;">';
		if (!orders || !orders.length) {
			html += '<div style="padding:12px;color:#64748b;">暂无车唛未完工生产单。</div>';
		} else {
			html += '<table class="acc-rec-table"><thead><tr><th>生产单</th><th>客款号</th><th>客户</th><th>工序</th><th>数量</th></tr></thead><tbody>';
			orders.forEach((o) => {
				html += '<tr><td><a href="/desk/production-order/' + encodeURIComponent(o.name) + '">' + UI().escapeHtml(o.name) + "</a></td>";
				html += "<td>" + UI().escapeHtml(o.style_no || "-") + "</td>";
				html += "<td>" + UI().escapeHtml(o.customer || "-") + "</td>";
				html += "<td>" + UI().escapeHtml(o.process || "-") + "</td>";
				html += "<td>" + Number(o.qty || 0) + "</td></tr>";
			});
			html += "</tbody></table>";
		}
		html += "</div>";
		dlg.fields_dict.body.$wrapper.html(html);
		dlg.onhide = () => setTimeout(() => dlg.$wrapper && dlg.$wrapper.remove(), 250);
		dlg.show();
	}

	function renderDashboard() {
		const data = state.data;
		if (!data) return;
		const k = data.kpis || {};
		const filtersMeta = data.filters || {};

		let html = '<div class="acc-kpi-grid">';
		html += '<div class="acc-kpi-card" data-kpi="label"><div class="acc-kpi-lbl">车唛未完工款号</div><div class="acc-kpi-val" style="color:#1d4ed8;">' + Number(k.uncompleted_label_styles_count || 0) + "</div></div>";
		html += '<div class="acc-kpi-card" data-kpi="kit"><div class="acc-kpi-lbl">辅料齐套款号</div><div class="acc-kpi-val" style="color:#15803d;">' + Number(k.kit_complete_styles_count || 0) + "</div></div>";
		html += '<div class="acc-kpi-card" data-kpi="qc"><div class="acc-kpi-lbl">辅料待检验款号</div><div class="acc-kpi-val" style="color:#b45309;">' + Number(k.pending_qc_styles_count || 0) + "</div></div>";
		html += '<div class="acc-kpi-card" data-kpi="issue"><div class="acc-kpi-lbl">待处理领料单</div><div class="acc-kpi-val" style="color:#7e22ce;">' + Number(k.pending_issue_count || 0) + "</div></div>";
		html += '<div class="acc-kpi-card" data-kpi="return"><div class="acc-kpi-lbl">待处理退仓单</div><div class="acc-kpi-val" style="color:#dc2626;">' + Number(k.pending_return_count || 0) + "</div></div>";
		html += "</div>";

		html += '<div class="acc-filter-bar">';
		html += '<div><label style="font-size:12px;color:#475569;">客户筛选</label><select class="form-control input-sm" id="acc-f-cust"><option value="">全部客户</option>';
		(filtersMeta.customers || []).forEach((c) => {
			html += '<option value="' + UI().escapeHtml(c) + '"' + (state.customer === c ? " selected" : "") + ">" + UI().escapeHtml(c) + "</option>";
		});
		html += "</select></div>";

		html += '<div><label style="font-size:12px;color:#475569;">款号 / 生产单</label><input type="text" class="form-control input-sm" id="acc-f-style" placeholder="输入款号或生产单号" value="' + UI().escapeHtml(state.style_no) + '"></div>';

		html += '<div><label style="font-size:12px;color:#475569;">辅料类型</label><select class="form-control input-sm" id="acc-f-type"><option value="">全部辅料类型</option>';
		(filtersMeta.accessory_types || []).forEach((t) => {
			html += '<option value="' + UI().escapeHtml(t) + '"' + (state.accessory_type === t ? " selected" : "") + ">" + UI().escapeHtml(t) + "</option>";
		});
		html += "</select></div>";

		const stateOpts = [
			["in_production", "生产中（默认，不含已结案）"],
			["all", "全部辅料（含已结案）"],
			["pending_qc", "待质检 / QA审核"],
			["pending_card", "待制辅料卡"],
			["pending_putaway", "待入库上架"],
			["in_stock", "在库库存"],
			["issued", "已出库 / 部分出库"],
			["closed", "已退回结案"],
		];
		html += '<div><label style="font-size:12px;color:#475569;">完成状态</label><select class="form-control input-sm" id="acc-f-state">';
		stateOpts.forEach(([val, lbl]) => {
			html += '<option value="' + val + '"' + (state.state_filter === val ? " selected" : "") + ">" + lbl + "</option>";
		});
		html += "</select></div></div>";

		const allLocations = data.shelf_locations || [];
		const allCols = UI().groupShelfColumns(allLocations);
		const shelfZones = allCols.length ? allCols.map((c) => c.zone) : ["A", "B", "C", "D", "E", "F"];

		html += '<div class="acc-card"><div class="acc-card-head"><div class="acc-card-title">2D 辅料货架位置看板（点击货位查看详情）</div><span id="acc-shelf-count" style="font-size:12px;color:#64748b;">共 ' + allLocations.length + " 个货位</span></div>";
		html += '<div class="acc-shelf-toolbar">';
		html += '<input type="text" class="form-control input-sm acc-shelf-search" id="acc-shelf-search" placeholder="搜索货位如 A-12 / 135" value="' + UI().escapeHtml(state.shelf_query) + '">';
		html += '<div class="acc-shelf-pills">';
		[{ key: "ALL", label: "全部" }].concat(shelfZones.map((z) => ({ key: z, label: z }))).forEach((p) => {
			html +=
				'<button type="button" class="btn btn-xs ' +
				(state.shelf_zone === p.key ? "btn-primary" : "btn-default") +
				'" data-shelf-zone="' +
				UI().escapeHtml(p.key) +
				'">' +
				UI().escapeHtml(p.label) +
				"</button>";
		});
		html += "</div></div>";
		html += '<div id="acc-shelf-map-body"></div>';
		html += "</div>";

		const recs = data.records || [];
		html += '<div class="acc-card"><div class="acc-card-head"><div class="acc-card-title">辅料库存与流转明细（' + recs.length + " 条）</div></div>";
		if (!recs.length) {
			html += '<div style="color:#64748b;">当前筛选条件下暂无辅料记录。</div>';
		} else {
			html += '<div class="acc-rec-table-wrap"><table class="acc-rec-table"><thead><tr><th>记录号</th><th>客款号</th><th>客户</th><th>辅料类型</th><th>来料日期</th><th>实收 / 库存</th><th>货位</th><th>质检 / 辅料卡</th><th>状态</th></tr></thead><tbody>';
			recs.forEach((r) => {
				html += '<tr><td><a href="/desk/accessory-record/' + encodeURIComponent(r.name) + '">' + UI().escapeHtml(r.name) + "</a></td>";
				html += "<td>" + UI().escapeHtml(r.style_no || r.production_order) + "</td>";
				html += "<td>" + UI().escapeHtml(r.customer || "-") + "</td>";
				html += "<td>" + UI().escapeHtml(r.accessory_type) + "</td>";
				html += "<td>" + UI().escapeHtml(r.receipt_date || "-") + "</td>";
				html += "<td>" + Number(r.received_qty || 0) + " / <b>" + Number(r.current_stock_qty || 0) + "</b> " + UI().escapeHtml(r.uom || "") + "</td>";
				html += "<td>" + UI().escapeHtml(r.shelf_location || "-") + "</td>";
				html += "<td>" + UI().statusPill(r.qc_status) + " " + UI().statusPill(r.trim_card_status) + "</td>";
				html += "<td>" + UI().statusPill(r.lifecycle_status) + "</td></tr>";
			});
			html += "</tbody></table></div>";

			html += '<div class="acc-rec-cards">';
			recs.forEach((r) => {
				html += '<a href="/desk/accessory-record/' + encodeURIComponent(r.name) + '" style="display:block;border:1px solid #e2e8f0;border-radius:10px;padding:10px;background:#f8fafc;color:inherit;text-decoration:none;">';
				html += '<div style="display:flex;justify-content:space-between;align-items:center;gap:6px;"><b>' + UI().escapeHtml(r.style_no || r.production_order) + " · " + UI().escapeHtml(r.accessory_type) + "</b>" + UI().statusPill(r.lifecycle_status) + "</div>";
				html += '<div style="font-size:12px;color:#475569;margin-top:4px;">客户：' + UI().escapeHtml(r.customer || "-") + " · 日期：" + UI().escapeHtml(r.receipt_date || "-") + " · 货位：" + UI().escapeHtml(r.shelf_location || "-") + "</div>";
				html += '<div style="font-size:12.5px;margin-top:4px;">实收 ' + Number(r.received_qty || 0) + " · <strong>当前库存 " + Number(r.current_stock_qty || 0) + " " + UI().escapeHtml(r.uom || "") + "</strong></div>";
				html += "</a>";
			});
			html += "</div>";
		}
		html += "</div>";

		$root.html(html);

		// 入库超过 6 个月红点，3–6 个月黄点，3 个月以内绿点（按自然月计算）。
		function receiptAgeClass(dateStr) {
			const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(dateStr || ""));
			if (!m) return "age-none";
			const y = Number(m[1]), mo = Number(m[2]) - 1, d = Number(m[3]);
			const today = new Date();
			today.setHours(0, 0, 0, 0);
			const plusMonths = (n) => {
				const t = new Date(y, mo + n, 1);
				const lastDay = new Date(t.getFullYear(), t.getMonth() + 1, 0).getDate();
				t.setDate(Math.min(d, lastDay));
				return t;
			};
			if (today > plusMonths(6)) return "age-old";
			if (today >= plusMonths(3)) return "age-mid";
			return "age-new";
		}

		function shelfItemCardHtml(it) {
			const esc = UI().escapeHtml;
			const cust = it.customer || "-";
			const style = it.style_no || it.production_order || "-";
			const uom = it.uom || "PCS";
			const ageTitle = { "age-old": "入库超过 6 个月", "age-mid": "入库 3–6 个月", "age-new": "入库 3 个月以内", "age-none": "无入库日期" };
			const ageCls = receiptAgeClass(it.receipt_date);
			let h = '<div class="acc-map-item" title="' + esc(cust + " · " + style) + '">';
			h += '<div class="acc-mi-row"><span class="acc-mi-cust">' + esc(cust) + '</span><span class="acc-mi-style">' + esc(style) + "</span></div>";
			h += '<div class="acc-mi-row"><span class="acc-mi-type">' + esc(it.accessory_type || "-") + '</span><span class="acc-mi-qty">' + Number(it.current_stock_qty || 0) + '<span class="acc-mi-uom">' + esc(uom) + "</span></span></div>";
			h += '<div class="acc-mi-row acc-mi-date"><span class="acc-mi-dot ' + ageCls + '" title="' + ageTitle[ageCls] + '"></span>' + esc(it.receipt_date || "无入库日期") + "</div>";
			h += "</div>";
			return h;
		}

		function renderShelfMapBody() {
			const filtered = UI().filterShelfLocations(allLocations, state.shelf_zone, state.shelf_query);
			const $count = $root.find("#acc-shelf-count");
			$count.text(
				filtered.length === allLocations.length
					? "共 " + allLocations.length + " 个货位"
					: "显示 " + filtered.length + " / " + allLocations.length + " 个货位"
			);

			const pairs = UI().pairShelfColumns(UI().groupShelfColumns(filtered));
			const $body = $root.find("#acc-shelf-map-body");
			if (!pairs.length) {
				$body.html('<div style="padding:16px;text-align:center;color:#64748b;">未找到匹配的货位。</div>');
				return;
			}

			let mapHtml = '<div class="acc-shelf-racks">';
			pairs.forEach((pair) => {
				mapHtml += '<div class="acc-shelf-pair' + (pair.length === 1 ? " single" : "") + '">';
				pair.forEach((col) => {
					const headText = col.rangeLabel ? col.zone + " (" + col.rangeLabel + ")" : col.zone;
					mapHtml += '<div class="acc-shelf-col">';
					mapHtml += '<div class="acc-shelf-col-head">' + UI().escapeHtml(headText) + "</div>";
					mapHtml += '<div class="acc-shelf-col-list">';
					col.bins.forEach((b) => {
						const items = b.items || [];
						mapHtml += '<div class="acc-map-bin ' + (items.length ? "has-items" : "") + '" data-bin-code="' + UI().escapeHtml(b.location_code) + '">';
						mapHtml += '<div style="display:flex;justify-content:space-between;align-items:center;"><b style="font-size:13px;">' + UI().escapeHtml(b.location_code) + '</b><span style="font-size:11px;color:#475569;">' + items.length + " 项</span></div>";
						items.slice(0, 3).forEach((it) => {
							mapHtml += shelfItemCardHtml(it);
						});
						if (items.length > 3) {
							mapHtml += '<div style="font-size:11px;color:#15803d;font-weight:700;">+' + (items.length - 3) + " 项更多...</div>";
						}
						mapHtml += "</div>";
					});
					mapHtml += "</div></div>";
				});
				mapHtml += "</div>";
			});
			mapHtml += "</div>";
			$body.html(mapHtml);
		}

		renderShelfMapBody();

		$root.find("#acc-shelf-search").on("input", function () {
			state.shelf_query = $(this).val() || "";
			renderShelfMapBody();
		});
		$root.find("[data-shelf-zone]").on("click", function () {
			state.shelf_zone = $(this).attr("data-shelf-zone") || "ALL";
			$root.find("[data-shelf-zone]").each(function () {
				const active = $(this).attr("data-shelf-zone") === state.shelf_zone;
				$(this).toggleClass("btn-primary", active).toggleClass("btn-default", !active);
			});
			renderShelfMapBody();
		});

		$root.find("#acc-f-cust").on("change", function () {
			state.customer = $(this).val();
			loadDashboard();
		});
		$root.find("#acc-f-type").on("change", function () {
			state.accessory_type = $(this).val();
			loadDashboard();
		});
		$root.find("#acc-f-state").on("change", function () {
			state.state_filter = $(this).val();
			loadDashboard();
		});
		$root.find("#acc-f-style").on("keydown", function (e) {
			if (e.key === "Enter") {
				e.preventDefault();
				state.style_no = $(this).val().trim();
				loadDashboard();
			}
		}).on("change", function () {
			const nextVal = $(this).val().trim();
			if (nextVal === state.style_no) return;
			state.style_no = nextVal;
			loadDashboard();
		});

		$root.find("#acc-shelf-map-body").on("click", "[data-bin-code]", function () {
			const code = $(this).attr("data-bin-code");
			const bin = allLocations.find((b) => b.location_code === code);
			if (bin) openBinModal(bin);
		});

		$root.find('[data-kpi="label"]').on("click", () => openUncompletedLabelModal(data.uncompleted_label_orders));
		$root.find('[data-kpi="kit"]').on("click", () => {
			state.state_filter = "in_production";
			loadDashboard();
		});
		$root.find('[data-kpi="qc"]').on("click", () => {
			state.state_filter = "pending_qc";
			loadDashboard();
		});
		$root.find('[data-kpi="issue"]').on("click", () => {
			frappe.route_options = { issue_status: ["in", ["草稿", "在途"]] };
			frappe.set_route("List", "Accessory Issue");
		});
		$root.find('[data-kpi="return"]').on("click", () => {
			frappe.route_options = { return_status: ["in", ["草稿", "待仓库签收"]] };
			frappe.set_route("List", "Accessory Return");
		});
	}

	function loadDashboard() {
		frappe
			.xcall("accessories_management.api.get_dashboard_data", {
				customer: state.customer,
				style_no: state.style_no,
				accessory_type: state.accessory_type,
				state_filter: state.state_filter,
			})
			.then((res) => {
				state.data = res;
				renderDashboard();
			});
	}

	function syncDashboardFromRoute() {
		let routeStyleChanged = false;
		if (frappe.route_options && frappe.route_options.style_no) {
			state.style_no = frappe.route_options.style_no || "";
			delete frappe.route_options.style_no;
			routeStyleChanged = true;
		}
		if (wrapper.__acc_just_loaded && !routeStyleChanged) {
			return;
		}
		loadDashboard();
	}

	wrapper._syncAccDashboard = syncDashboardFromRoute;
	wrapper.__acc_just_loaded = true;
	setTimeout(() => {
		wrapper.__acc_just_loaded = false;
	}, 150);
	loadDashboard();
};

frappe.pages["accessories-dashboard"].on_page_show = function (wrapper) {
	if (wrapper && typeof wrapper._syncAccDashboard === "function") {
		wrapper._syncAccDashboard();
	}
};
