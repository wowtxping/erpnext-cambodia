frappe.pages["yarn-dashboard"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("纱线仓库 2D 看板"),
		single_column: true,
	});

	const UI = () => window.YarnUI;
	UI().injectCommonStyles();

	if (!document.getElementById("yarn-dash-css")) {
		$("<style id='yarn-dash-css'>").html(`
.yarn-dash { display: flex; flex-direction: column; gap: 14px; padding: 10px 4px 24px; }
.yarn-kpi-grid { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 10px; }
.yarn-kpi-card { border: 1px solid #cbd5e1; border-radius: 12px; background: #fff; padding: 12px 14px; cursor: pointer; }
.yarn-kpi-lbl { font-size: 12.5px; color: #475569; font-weight: 600; }
.yarn-kpi-val { font-size: 22px; font-weight: 800; margin-top: 4px; font-variant-numeric: tabular-nums; }
.yarn-kpi-sub { font-size: 11.5px; color: #64748b; margin-top: 2px; }
.yarn-filter-bar { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; background: #fff; border: 1px solid #cbd5e1; border-radius: 12px; padding: 12px; }
.yarn-map-bin { border: 1px solid #cbd5e1; border-radius: 10px; padding: 9px; background: #f8fafc; cursor: pointer; min-height: 92px; display: flex; flex-direction: column; gap: 4px; }
.yarn-map-bin.has-items { background: #f0fdf4; border-color: #86efac; }
.yarn-map-item { font-size: 11px; background: #fff; border: 1px solid #dcfce7; border-radius: 6px; padding: 3px 5px; line-height: 1.3; }
.yarn-rec-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.yarn-rec-table th, .yarn-rec-table td { padding: 8px 10px; border-bottom: 1px solid #e2e8f0; text-align: left; }
.yarn-rec-table th { background: #f8fafc; font-weight: 700; color: #334155; }
.yarn-rec-cards { display: none; flex-direction: column; gap: 8px; }
@media (max-width: 991px) {
	.yarn-kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
	.yarn-filter-bar { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 767px) {
	.yarn-kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
	.yarn-kpi-card:first-child { grid-column: 1 / -1; }
	.yarn-filter-bar { grid-template-columns: 1fr; }
	.yarn-rec-table-wrap { display: none; }
	.yarn-rec-cards { display: flex; }
}
		`).appendTo("head");
	}

	const $root = $('<div class="yarn-dash"></div>').appendTo(page.body);
	const state = {
		customer: "",
		style_no: (frappe.route_options && frappe.route_options.style_no) || "",
		composition: "",
		state_filter: "in_production",
		data: null,
	};
	if (frappe.route_options && frappe.route_options.style_no) {
		delete frappe.route_options.style_no;
	}
	let skipNextShow = false;

	page.set_primary_action(__("+ 纱线接收"), () => frappe.new_doc("Yarn Receipt"));
	page.add_inner_button(__("+ 纱线出库"), () => frappe.new_doc("Yarn Issue"));
	page.add_inner_button(__("+ 纱线退仓"), () => frappe.new_doc("Yarn Return"));
	page.add_inner_button(__("成分标准设置"), () => UI().openFiberStandardsModal());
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
			html = '<div style="padding:12px;color:#64748b;">当前筛选条件下该货位暂无在库纱线。</div>';
		} else {
			html = '<div style="display:flex;flex-direction:column;gap:8px;">';
			items.forEach((it) => {
				html += '<div style="border:1px solid #cbd5e1;border-radius:10px;padding:10px;background:#f8fafc;display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;">';
				html += '<div><b>' + UI().escapeHtml(it.style_no || it.production_order) + " · " + UI().escapeHtml(it.composition_summary) + " (" + UI().escapeHtml(it.color_name || "") + " / " + UI().escapeHtml(it.dye_lot || "") + ")</b> " + UI().statusPill(it.lifecycle_status);
				html += '<div style="font-size:12px;color:#475569;margin-top:2px;">客户：' + UI().escapeHtml(it.customer || "-") + " · 来料日期：" + UI().escapeHtml(it.receipt_date || "-") + " · <strong>在库：" + Number(it.current_stock_bags || 0) + " 包 / " + Number(it.current_stock_weight_kg || 0).toFixed(2) + " KG</strong></div></div>";
				html += '<div style="display:flex;gap:6px;"><a class="btn btn-xs btn-default" href="/desk/yarn-record/' + encodeURIComponent(it.name) + '">记录详情</a>';
				html += '<button type="button" class="btn btn-xs btn-primary" data-bin-issue="' + UI().escapeHtml(it.production_order) + '">出库</button></div></div>';
			});
			html += "</div>";
		}
		dlg.fields_dict.body.$wrapper.html(html);
		dlg.fields_dict.body.$wrapper.find("[data-bin-issue]").on("click", function () {
			const po = $(this).attr("data-bin-issue");
			dlg.hide();
			frappe.new_doc("Yarn Issue", { production_order: po });
		});
		dlg.onhide = () => setTimeout(() => dlg.$wrapper && dlg.$wrapper.remove(), 250);
		dlg.show();
	}

	function openUncompletedModal(rows) {
		const dlg = new frappe.ui.Dialog({
			title: __("未完工款号纱线库存与货架分布 ({0} 款)", [(rows || []).length]),
			size: "large",
			fields: [{ fieldtype: "HTML", fieldname: "body" }],
		});
		let html = '<div style="max-height:60vh;overflow:auto;">';
		if (!rows || !rows.length) {
			html += '<div style="padding:12px;color:#64748b;">暂无未完工生产单。</div>';
		} else {
			html += '<table class="yarn-rec-table"><thead><tr><th>生产单</th><th>客款号</th><th>客户</th><th>在库包数/重量</th><th>所在货架</th></tr></thead><tbody>';
			rows.forEach((r) => {
				html += '<tr><td><a href="/desk/production-order/' + encodeURIComponent(r.production_order) + '">' + UI().escapeHtml(r.production_order) + "</a></td>";
				html += "<td>" + UI().escapeHtml(r.style_no || "-") + "</td>";
				html += "<td>" + UI().escapeHtml(r.customer || "-") + "</td>";
				html += "<td><b>" + Number(r.stock_bags || 0) + " 包 / " + Number(r.stock_weight_kg || 0).toFixed(2) + " KG</b></td>";
				html += "<td>" + UI().escapeHtml(r.shelves || "-") + "</td></tr>";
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

		let html = '<div class="yarn-kpi-grid">';
		html += '<div class="yarn-kpi-card" data-kpi="uncompleted"><div class="yarn-kpi-lbl">未完工款号纱线汇总（点击看货架）</div><div class="yarn-kpi-val" style="color:#1d4ed8;">' + Number(k.uncompleted_styles_count || 0) + ' 款</div><div class="yarn-kpi-sub">在库 ' + Number(k.uncompleted_yarn_bags || 0) + " 包 / " + Number(k.uncompleted_yarn_weight_kg || 0).toFixed(2) + " KG</div></div>";
		html += '<div class="yarn-kpi-card" data-kpi="complete"><div class="yarn-kpi-lbl">纱线到齐款号</div><div class="yarn-kpi-val" style="color:#15803d;">' + Number(k.yarn_complete_styles_count || 0) + "</div></div>";
		html += '<div class="yarn-kpi-card" data-kpi="qc"><div class="yarn-kpi-lbl">纱线待检验款号</div><div class="yarn-kpi-val" style="color:#b45309;">' + Number(k.pending_qc_styles_count || 0) + "</div></div>";
		html += '<div class="yarn-kpi-card" data-kpi="issue"><div class="yarn-kpi-lbl">待处理领纱单</div><div class="yarn-kpi-val" style="color:#7e22ce;">' + Number(k.pending_issue_count || 0) + "</div></div>";
		html += '<div class="yarn-kpi-card" data-kpi="return"><div class="yarn-kpi-lbl">待处理退纱单</div><div class="yarn-kpi-val" style="color:#dc2626;">' + Number(k.pending_return_count || 0) + "</div></div>";
		html += "</div>";

		html += '<div class="yarn-filter-bar">';
		html += '<div><label style="font-size:12px;color:#475569;">客户筛选</label><select class="form-control input-sm" id="yarn-f-cust"><option value="">全部客户</option>';
		(filtersMeta.customers || []).forEach((c) => {
			html += '<option value="' + UI().escapeHtml(c) + '"' + (state.customer === c ? " selected" : "") + ">" + UI().escapeHtml(c) + "</option>";
		});
		html += "</select></div>";

		html += '<div><label style="font-size:12px;color:#475569;">款号 / 生产单</label><input type="text" class="form-control input-sm" id="yarn-f-style" placeholder="输入款号或生产单号" value="' + UI().escapeHtml(state.style_no) + '"></div>';

		html += '<div><label style="font-size:12px;color:#475569;">纱线成分</label><select class="form-control input-sm" id="yarn-f-comp"><option value="">全部成分</option>';
		(filtersMeta.compositions || []).forEach((c) => {
			html += '<option value="' + UI().escapeHtml(c) + '"' + (state.composition === c ? " selected" : "") + ">" + UI().escapeHtml(c) + "</option>";
		});
		html += "</select></div>";

		const stateOpts = [
			["in_production", "生产中（默认，不含已结案）"],
			["all", "全部纱线（含已结案）"],
			["pending_qc", "待质检 / QA审核"],
			["pending_putaway", "待入库上架"],
			["in_stock", "在库库存"],
			["issued", "已出库 / 部分出库"],
			["closed", "已退回结案"],
		];
		html += '<div><label style="font-size:12px;color:#475569;">完工状态</label><select class="form-control input-sm" id="yarn-f-state">';
		stateOpts.forEach(([val, lbl]) => {
			html += '<option value="' + val + '"' + (state.state_filter === val ? " selected" : "") + ">" + lbl + "</option>";
		});
		html += "</select></div></div>";

		html += '<div class="yarn-card"><div class="yarn-card-head"><div class="yarn-card-title">2D 纱线货架位置看板（点击货位查看详情）</div><span style="font-size:12px;color:#64748b;">共 ' + (data.shelf_locations || []).length + " 个货位</span></div>";
		const byZone = {};
		(data.shelf_locations || []).forEach((loc) => {
			const z = loc.zone || "其他区";
			if (!byZone[z]) byZone[z] = [];
			byZone[z].push(loc);
		});
		Object.keys(byZone).forEach((z) => {
			const bins = byZone[z];
			const maxCol = Math.max(2, ...bins.map((b) => Number(b.col_index) || 1));
			html += '<div class="yarn-shelf-zone"><div class="yarn-shelf-zone-title">' + UI().escapeHtml(z) + "</div>";
			html += '<div class="yarn-shelf-grid" style="grid-template-columns:repeat(' + Math.min(maxCol, 6) + ',minmax(0,1fr));">';
			bins.forEach((b) => {
				const items = b.items || [];
				html += '<div class="yarn-map-bin ' + (items.length ? "has-items" : "") + '" data-bin-code="' + UI().escapeHtml(b.location_code) + '">';
				html += '<div style="display:flex;justify-content:space-between;align-items:center;"><b style="font-size:13px;">' + UI().escapeHtml(b.location_code) + '</b><span style="font-size:11px;color:#475569;">' + items.length + " 批</span></div>";
				items.slice(0, 3).forEach((it) => {
					html += '<div class="yarn-map-item"><b>' + UI().escapeHtml(it.customer || "-") + "</b> · " + UI().escapeHtml(it.composition_summary) + "<br>" + UI().escapeHtml(it.receipt_date || "") + " · <b>" + Number(it.current_stock_bags || 0) + "包/" + Number(it.current_stock_weight_kg || 0).toFixed(1) + "KG</b></div>";
				});
				if (items.length > 3) {
					html += '<div style="font-size:11px;color:#15803d;font-weight:700;">+' + (items.length - 3) + " 批更多...</div>";
				}
				html += "</div>";
			});
			html += "</div></div>";
		});
		html += "</div>";

		const recs = data.records || [];
		html += '<div class="yarn-card"><div class="yarn-card-head"><div class="yarn-card-title">纱线库存与流转明细（' + recs.length + " 条）</div></div>";
		if (!recs.length) {
			html += '<div style="color:#64748b;">当前筛选条件下暂无纱线记录。</div>';
		} else {
			html += '<div class="yarn-rec-table-wrap"><table class="yarn-rec-table"><thead><tr><th>记录号</th><th>客款号</th><th>客户</th><th>成分 / 支数 / 颜色</th><th>缸号</th><th>来料日期</th><th>库存(包/KG)</th><th>货位</th><th>状态</th></tr></thead><tbody>';
			recs.forEach((r) => {
				html += '<tr><td><a href="/desk/yarn-record/' + encodeURIComponent(r.name) + '">' + UI().escapeHtml(r.name) + "</a></td>";
				html += "<td>" + UI().escapeHtml(r.style_no || r.production_order) + "</td>";
				html += "<td>" + UI().escapeHtml(r.customer || "-") + "</td>";
				html += "<td>" + UI().escapeHtml(r.composition_summary) + " · " + UI().escapeHtml(r.yarn_count || "-") + " · " + UI().escapeHtml(r.color_name || "-") + "</td>";
				html += "<td>" + UI().escapeHtml(r.dye_lot || "-") + "</td>";
				html += "<td>" + UI().escapeHtml(r.receipt_date || "-") + "</td>";
				html += "<td><b>" + Number(r.current_stock_bags || 0) + " 包 / " + Number(r.current_stock_weight_kg || 0).toFixed(2) + " KG</b></td>";
				html += "<td>" + UI().escapeHtml(r.shelf_location || "-") + "</td>";
				html += "<td>" + UI().statusPill(r.lifecycle_status) + "</td></tr>";
			});
			html += "</tbody></table></div>";

			html += '<div class="yarn-rec-cards">';
			recs.forEach((r) => {
				html += '<a href="/desk/yarn-record/' + encodeURIComponent(r.name) + '" style="display:block;border:1px solid #e2e8f0;border-radius:10px;padding:10px;background:#f8fafc;color:inherit;text-decoration:none;">';
				html += '<div style="display:flex;justify-content:space-between;align-items:center;gap:6px;"><b>' + UI().escapeHtml(r.style_no || r.production_order) + " · " + UI().escapeHtml(r.composition_summary) + "</b>" + UI().statusPill(r.lifecycle_status) + "</div>";
				html += '<div style="font-size:12px;color:#475569;margin-top:4px;">客户：' + UI().escapeHtml(r.customer || "-") + " · 缸号：" + UI().escapeHtml(r.dye_lot || "-") + " · 货位：" + UI().escapeHtml(r.shelf_location || "-") + "</div>";
				html += '<div style="font-size:12.5px;margin-top:4px;">库存 <strong>' + Number(r.current_stock_bags || 0) + " 包 / " + Number(r.current_stock_weight_kg || 0).toFixed(2) + " KG</strong></div>";
				html += "</a>";
			});
			html += "</div>";
		}
		html += "</div>";

		$root.html(html);

		$root.find("#yarn-f-cust").on("change", function () { state.customer = $(this).val(); loadDashboard(); });
		$root.find("#yarn-f-comp").on("change", function () { state.composition = $(this).val(); loadDashboard(); });
		$root.find("#yarn-f-state").on("change", function () { state.state_filter = $(this).val(); loadDashboard(); });
		$root.find("#yarn-f-style").on("keydown", function (e) {
			if (e.key === "Enter") {
				e.preventDefault();
				const nextVal = $(this).val().trim();
				$(this).data("last-submitted", nextVal);
				state.style_no = nextVal;
				loadDashboard();
			}
		}).on("change", function () {
			const nextVal = $(this).val().trim();
			if ($(this).data("last-submitted") === nextVal && state.style_no === nextVal) return;
			$(this).data("last-submitted", nextVal);
			state.style_no = nextVal;
			loadDashboard();
		});

		$root.find("[data-bin-code]").on("click", function () {
			const code = $(this).attr("data-bin-code");
			const bin = (data.shelf_locations || []).find((b) => b.location_code === code);
			if (bin) openBinModal(bin);
		});

		$root.find('[data-kpi="uncompleted"]').on("click", () => openUncompletedModal(data.uncompleted_style_yarns));
		$root.find('[data-kpi="complete"]').on("click", () => { state.state_filter = "in_production"; loadDashboard(); });
		$root.find('[data-kpi="qc"]').on("click", () => { state.state_filter = "pending_qc"; loadDashboard(); });
		$root.find('[data-kpi="issue"]').on("click", () => {
			frappe.route_options = { issue_status: ["in", ["草稿", "待签收"]] };
			frappe.set_route("List", "Yarn Issue");
		});
		$root.find('[data-kpi="return"]').on("click", () => {
			frappe.route_options = { return_status: ["in", ["草稿", "待仓库签收"]] };
			frappe.set_route("List", "Yarn Return");
		});
	}

	function loadDashboard() {
		frappe
			.xcall("yarn_management.api.get_yarn_dashboard_data", {
				customer: state.customer,
				style_no: state.style_no,
				composition: state.composition,
				state_filter: state.state_filter,
			})
			.then((res) => {
				state.data = res;
				renderDashboard();
			});
	}

	wrapper.yarn_dashboard_on_show = function () {
		const routeStyle = frappe.route_options && frappe.route_options.style_no;
		if (routeStyle) {
			delete frappe.route_options.style_no;
			state.style_no = routeStyle;
			skipNextShow = false;
			loadDashboard();
			return;
		}
		if (skipNextShow) {
			skipNextShow = false;
			return;
		}
		loadDashboard();
	};

	skipNextShow = true;
	loadDashboard();
};

frappe.pages["yarn-dashboard"].on_page_show = function (wrapper) {
	if (wrapper.yarn_dashboard_on_show) {
		wrapper.yarn_dashboard_on_show();
	}
};
