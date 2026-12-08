frappe.pages["accessories-records"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("辅料记录(按款号) Accessory Records"),
		single_column: true,
	});

	const UI = () => window.AccessoriesUI;
	UI().injectCommonStyles();

	if (!document.getElementById("acc-rec-style-css")) {
		$("<style id='acc-rec-style-css'>").html(`
.acc-rec-wrap { display: flex; flex-direction: column; gap: 12px; padding: 8px 2px 28px; }
.acc-rec-filters { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px;
	background: #fff; border: 1px solid #cbd5e1; border-radius: 12px; padding: 10px; }
.acc-rec-list { display: flex; flex-direction: column; gap: 10px; }
.acc-rec-style-card { border: 1px solid #cbd5e1; border-radius: 14px; background: #fff; padding: 13px 14px;
	cursor: pointer; display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: start; gap: 6px 10px;
	box-shadow: 0 1px 3px rgba(15,23,42,0.05); transition: border-color 0.15s, transform 0.12s; }
.acc-rec-style-card:hover { border-color: #2563eb; }
.acc-rec-style-card:active { transform: scale(0.99); }
.acc-rec-left { min-width: 0; flex: 1; display: flex; flex-direction: column; gap: 4px; }
.acc-rec-style-title { font-size: 16px; font-weight: 800; color: #0f172a; line-height: 1.25; word-break: break-word; }
.acc-rec-meta { font-size: 12.5px; color: #475569; line-height: 1.4; }
.acc-rec-badges { display: flex; flex-direction: column; align-items: flex-end; gap: 5px; flex-shrink: 0; }
.acc-rec-arrival-pill { display: inline-flex; align-items: center; gap: 4px; padding: 3px 9px; border-radius: 999px; font-size: 12px; font-weight: 800; white-space: nowrap; }
.acc-rec-arrival-pill.ok { background: #dcfce7; color: #15803d; border: 1px solid #86efac; }
.acc-rec-arrival-pill.no { background: #fef2f2; color: #b91c1c; border: 1px solid #fecaca; }
.acc-rec-pp-pill { display: inline-flex; align-items: center; gap: 3px; padding: 2px 9px; border-radius: 999px; font-size: 12px; font-weight: 800; white-space: nowrap; }
.acc-rec-pp-pill.ok { background: #ecfdf5; color: #15803d; border: 1px solid #a7f3d0; }
.acc-rec-pp-pill.no { background: #f8fafc; color: #64748b; border: 1px solid #cbd5e1; }
.acc-rec-type-chips { grid-column: 1; display: flex; flex-wrap: wrap; gap: 4px; min-width: 0; }
.acc-rec-pp-corner { grid-column: 2; justify-self: end; align-self: end; }
.acc-rec-type-chip { display: inline-flex; align-items: baseline; gap: 5px; min-width: 0; max-width: 100%;
	font-size: 11px; padding: 1px 7px; border-radius: 999px; background: #f1f5f9; color: #334155; font-weight: 600; }
.acc-rec-type-name { min-width: 0; overflow-wrap: anywhere; }
.acc-rec-type-qty { flex-shrink: 0; white-space: nowrap; font-variant-numeric: tabular-nums; font-weight: 800; }
.acc-rec-type-qty.positive { color: #15803d; }
.acc-rec-type-qty.negative { color: #b91c1c; }
.acc-rec-check-card { border: 1px solid #cbd5e1; border-radius: 14px; background: #fff; padding: 14px; display: flex; flex-direction: column; gap: 10px; }
.acc-rec-check-row { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; padding: 8px 10px; border-radius: 10px; background: #f8fafc; border: 1px solid #e2e8f0; }
.acc-rec-type-card { border: 1px solid #cbd5e1; border-radius: 12px; background: #fff; padding: 12px 13px; display: flex; flex-direction: column; gap: 8px; }
.acc-rec-type-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; }
.acc-rec-type-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; font-size: 12.5px; }
.acc-rec-kv { background: #f8fafc; border-radius: 8px; padding: 6px 8px; }
.acc-rec-kv-lbl { font-size: 11px; color: #64748b; }
.acc-rec-kv-val { font-size: 13.5px; font-weight: 700; color: #0f172a; margin-top: 1px; }
@media (max-width: 991px) {
	.acc-rec-filters { grid-template-columns: repeat(2, minmax(0, 1fr)); }
	.acc-rec-type-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 767px) {
	/* 手机端：“订单 N 件 · 辅料 x/y 项达标”一起放到第二行 */
	.acc-rec-meta-qty { display: block; }
	.acc-rec-meta-sep { display: none; }
}
@media (max-width: 480px) {
	.acc-rec-filters { grid-template-columns: 1fr; }
}
		`).appendTo("head");
	}

	const $root = $('<div class="acc-rec-wrap"></div>').appendTo(page.body);
	const state = {
		style_no: "",
		customer: "",
		status_filter: "all",
		arrival_filter: "all",
		listData: null,
	};

	function esc(v) {
		return UI().escapeHtml(v);
	}

	function currentPoFromRoute() {
		const r = frappe.get_route ? frappe.get_route() : [];
		return r && r[0] === "accessories-records" && r[1] ? decodeURIComponent(r[1]) : "";
	}

	function arrivalBadgeHtml(isComplete, label) {
		return (
			'<span class="acc-rec-arrival-pill ' +
			(isComplete ? "ok" : "no") +
			'">' +
			(isComplete ? "✓ " : "● ") +
			esc(label || (isComplete ? "已来齐" : "未齐")) +
			"</span>"
		);
	}

	// PP线只有到/没到两种状态，和辅料是否来齐无关。
	function ppLineBadgeHtml(arrived) {
		return '<span class="acc-rec-pp-pill ' + (arrived ? "ok" : "no") + '">' + (arrived ? "PP线 ✔" : "PP线 ×") + "</span>";
	}

	function ensureListShell() {
		let $shell = $root.find(".acc-rec-list-shell");
		if ($shell.length) return $shell;

		const statusOpts = [
			["all", __("全部流程状态")],
			["待质检", __("待质检")],
			["质检中", __("质检中")],
			["待制卡", __("待制卡")],
			["待入库", __("待入库")],
			["在库", __("在库")],
			["部分出库", __("部分出库")],
			["已出库", __("已出库")],
			["已退回结案", __("已退回结案")],
		]
			.map(
				(o) =>
					'<option value="' +
					o[0] +
					'"' +
					(state.status_filter === o[0] ? " selected" : "") +
					">" +
					esc(o[1]) +
					"</option>"
			)
			.join("");

		const arrivalOpts = [
			["all", __("来齐状态：全部")],
			["complete", __("仅看已来齐")],
			["incomplete", __("仅看未齐")],
		]
			.map(
				(o) =>
					'<option value="' +
					o[0] +
					'"' +
					(state.arrival_filter === o[0] ? " selected" : "") +
					">" +
					esc(o[1]) +
					"</option>"
			)
			.join("");

		$root.html(
			'<div class="acc-rec-list-shell" style="display:flex;flex-direction:column;gap:12px;">' +
				'<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;">' +
				'<div style="font-size:13px;color:#475569;" data-list-summary></div>' +
				'<div style="display:flex;gap:8px;flex-wrap:wrap;">' +
				'<button type="button" class="btn btn-sm btn-default" data-act="raw-list">' +
				__("明细台账") +
				"</button>" +
				'<button type="button" class="btn btn-sm btn-primary" data-act="new-receipt">' +
				__("+ 辅料接收") +
				"</button></div></div>" +
				'<div class="acc-rec-filters">' +
				'<input type="search" class="form-control input-sm" data-flt="style_no" placeholder="' +
				__("搜索款号 / 生产单...") +
				'" value="' +
				esc(state.style_no) +
				'">' +
				'<select class="form-control input-sm" data-flt="customer"><option value="">' +
				__("全部客户") +
				"</option></select>" +
				'<select class="form-control input-sm" data-flt="status_filter">' +
				statusOpts +
				"</select>" +
				'<select class="form-control input-sm" data-flt="arrival_filter">' +
				arrivalOpts +
				"</select></div>" +
				'<div class="acc-rec-list-body"></div></div>'
		);

		$shell = $root.find(".acc-rec-list-shell");
		$shell.find('[data-act="raw-list"]').on("click", () => frappe.set_route("List", "Accessory Record"));
		$shell.find('[data-act="new-receipt"]').on("click", () => frappe.new_doc("Accessory Receipt"));

		let timer = null;
		$shell.find('[data-flt="style_no"]').on("input", function () {
			state.style_no = this.value || "";
			clearTimeout(timer);
			timer = setTimeout(loadList, 250);
		});
		$shell.find('select[data-flt]').on("change", function () {
			state[$(this).attr("data-flt")] = this.value || "";
			loadList();
		});
		$shell.find(".acc-rec-list-body").on("click", ".acc-rec-style-card", function () {
			const po = $(this).attr("data-po");
			if (po) frappe.set_route("accessories-records", po);
		});
		return $shell;
	}

	function renderList() {
		const data = state.listData || { styles: [], filters: { customers: [] }, summary: {} };
		const styles = data.styles || [];
		const customers = (data.filters && data.filters.customers) || [];
		const $shell = ensureListShell();

		$shell
			.find("[data-list-summary]")
			.html("共 <b>" + styles.length + "</b> 个款号 · 已来齐 <b>" + ((data.summary && data.summary.arrived_complete_styles) || 0) + "</b>");

		const $custSel = $shell.find('select[data-flt="customer"]');
		const custKey = customers.join("\n");
		if ($custSel.data("custKey") !== custKey) {
			$custSel.data("custKey", custKey);
			$custSel.html(
				'<option value="">' +
					__("全部客户") +
					"</option>" +
					customers
						.map(
							(c) =>
								'<option value="' +
								esc(c) +
								'"' +
								(state.customer === c ? " selected" : "") +
								">" +
								esc(c) +
								"</option>"
						)
						.join("")
			);
		}
		$custSel.val(state.customer);
		$shell.find('select[data-flt="status_filter"]').val(state.status_filter);
		$shell.find('select[data-flt="arrival_filter"]').val(state.arrival_filter);

		let bodyHtml = "";
		if (!styles.length) {
			bodyHtml =
				'<div class="acc-card" style="text-align:center;padding:28px;color:#64748b;">' +
				__("暂无符合条件的款号辅料记录") +
				"</div>";
		} else {
			bodyHtml = '<div class="acc-rec-list">';
			styles.forEach((s) => {
				const typeChips = (s.type_names || [])
					.map((name) => {
						const variance = s.type_variances?.[name];
						const qtyClass = variance > 0 ? " positive" : variance < 0 ? " negative" : "";
						const qty = variance > 0 ? "+" + variance : variance;
						const qtyHtml = Number.isInteger(variance)
							? '<span class="acc-rec-type-qty' + qtyClass + '">' + esc(qty) + "</span>"
							: "";
						return '<span class="acc-rec-type-chip"><span class="acc-rec-type-name">' + esc(name) + "</span>" + qtyHtml + "</span>";
					})
					.join("");
				bodyHtml +=
					'<div class="acc-rec-style-card" data-po="' +
					esc(s.production_order) +
					'">' +
					'<div class="acc-rec-left">' +
					'<div class="acc-rec-style-title">' +
					esc(s.style_no || s.production_order) +
					"</div>" +
					'<div class="acc-rec-meta">' +
					esc(s.production_order) +
					" · " +
					esc(s.customer || "-") +
					// 手机端：订单件数和辅料达标一起另起一行，不跟生产单、客户挤在同一行。
					'<span class="acc-rec-meta-qty"><span class="acc-rec-meta-sep"> · </span>' +
					__("订单 {0} 件", [s.order_qty || 0]) +
					" · " +
					__("辅料 {0}/{1} 项达标", [s.arrived_complete_types || 0, s.total_types || 0]) +
					"</span>" +
					"</div>" +
					"</div>" +
					'<div class="acc-rec-badges">' +
					UI().statusPill(s.lifecycle_status) +
					arrivalBadgeHtml(s.is_arrived_complete, s.arrival_label) +
					"</div>" +
					'<div class="acc-rec-type-chips">' + typeChips + "</div>" +
					// PP线标放在卡片右下角，不占右上角状态列的宽度。
					'<div class="acc-rec-pp-corner">' + ppLineBadgeHtml(s.pp_line_arrived) + "</div>" +
					"</div>";
			});
			bodyHtml += "</div>";
		}

		$shell.find(".acc-rec-list-body").html(bodyHtml);
	}

	function loadList() {
		frappe
			.xcall("accessories_management.api.get_style_records_list", {
				customer: state.customer,
				style_no: state.style_no,
				status_filter: state.status_filter,
				arrival_filter: state.arrival_filter,
			})
			.then((res) => {
				state.listData = res;
				if (!currentPoFromRoute()) renderList();
			});
	}

	function renderDetail(detail) {
		const h = detail.header || {};
		const arr = detail.arrival_summary || {};
		const ms = detail.manual_status || {};
		const pp = detail.pp_line || {};
		const types = detail.type_items || [];
		const po = h.production_order || "";

		let html =
			'<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;">' +
			'<button type="button" class="btn btn-sm btn-default" data-act="back">' +
			__("← 返回款号列表") +
			"</button>" +
			'<div style="display:flex;flex-wrap:wrap;gap:8px;">' +
			'<button type="button" class="btn btn-sm btn-primary" data-act="go-qc">' +
			__("分款号质检") +
			"</button>" +
			'<button type="button" class="btn btn-sm btn-default" data-act="go-card">' +
			__("辅料确认卡") +
			"</button></div></div>";

		html +=
			'<div class="acc-rec-check-card">' +
			'<div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px;">' +
			'<div><div style="font-size:18px;font-weight:800;color:#0f172a;">' +
			esc(h.style_no || po) +
			'</div><div style="font-size:12.5px;color:#475569;margin-top:2px;">' +
			esc(po) +
			" · " +
			esc(h.customer || "-") +
			" · " +
			__("订单数 {0} 件", [h.order_qty || 0]) +
			(h.delivery_date ? " · " + __("走货期 {0}", [h.delivery_date]) : "") +
			"</div></div>" +
			'<div class="acc-rec-badges">' +
			UI().statusPill(detail.lifecycle_status) +
			arrivalBadgeHtml(arr.is_arrived_complete, arr.arrival_label) +
			ppLineBadgeHtml(pp.arrived) +
			"</div></div>";

		html +=
			'<div class="acc-rec-check-row">' +
			'<div><div style="font-weight:700;font-size:13px;">' +
			(arr.all_types_exceed_order
				? '<span style="color:#15803d;">✓ ' + __("条件1：每种已收辅料均大于订单数量 ({0}/{1})", [arr.arrived_complete_types, arr.total_types]) + "</span>"
				: '<span style="color:#b91c1c;">✗ ' + __("条件1：需每种辅料实收 > 订单数 ({0}/{1} 达标)", [arr.arrived_complete_types, arr.total_types]) + "</span>") +
			'</div><div style="font-size:12px;color:#475569;margin-top:3px;">' +
			(arr.manual_confirmed
				? '<span style="color:#15803d;font-weight:700;">✓ ' + __("条件2：已人工确认辅料到齐") + "</span>" +
				  (ms.confirmed_by_name ? " (" + esc(ms.confirmed_by_name) + ")" : "")
				: '<span style="color:#b45309;font-weight:700;">● ' + __("条件2：待人工勾选确认辅料已到齐") + "</span>") +
			"</div></div>";

		if (detail.can_confirm) {
			html +=
				'<button type="button" class="btn btn-sm ' +
				(arr.manual_confirmed ? "btn-default" : "btn-success") +
				'" data-act="toggle-manual">' +
				(arr.manual_confirmed ? __("取消人工到齐确认") : __("✓ 人工确认辅料已到齐")) +
				"</button>";
		}
		html += "</div>";

		html +=
			'<div class="acc-rec-check-row">' +
			'<div><div style="font-weight:700;font-size:13px;">' +
			(pp.arrived
				? '<span style="color:#15803d;">✔ ' + __("PP线已到") + "</span>"
				: '<span style="color:#64748b;">× ' + __("PP线未到") + "</span>") +
			'</div><div style="font-size:12px;color:#475569;margin-top:3px;">' +
			(pp.arrived
				? esc([pp.marked_by_name, pp.marked_on ? String(pp.marked_on).slice(0, 16) : ""].filter(Boolean).join(" · ") || "-")
				: __("不用填数量，到了点一下即可")) +
			"</div></div>";
		if (detail.can_confirm) {
			html +=
				'<button type="button" class="btn btn-sm ' +
				(pp.arrived ? "btn-default" : "btn-success") +
				'" data-act="toggle-pp">' +
				(pp.arrived ? __("取消PP线") : __("+ 添加PP线")) +
				"</button>";
		}
		html += "</div></div>";

		if (!types.length) {
			html += '<div class="acc-card" style="text-align:center;color:#64748b;">' + __("该款号暂无在途辅料明细") + "</div>";
		} else {
			types.forEach((t) => {
				const recLinks = (t.records || [])
					.map(
						(r) =>
							'<a href="/desk/accessory-record/' +
							encodeURIComponent(r.name) +
							'" style="font-size:12px;font-weight:600;margin-right:8px;">' +
							esc(r.name) +
							" (" +
							esc(r.received_qty || 0) +
							")</a>"
					)
					.join("");
				const catSummary = (t.category_breakdowns || []).length
					? '<div style="font-size:12px;color:#0e7490;margin-bottom:4px;">' +
					  __("分类明细：{0}", [
							t.category_breakdowns
								.map((c) => {
									const po = String(c.po || "").trim();
									const label = String(c.label || "").trim();
									const prefix = po && label ? "PO:" + po + " " + label : po ? "PO:" + po : label || "-";
									return esc(prefix) + " " + esc(c.qty || 0);
								})
								.join(" / "),
					  ]) +
					  "</div>"
					: "";
				html +=
					'<div class="acc-rec-type-card">' +
					'<div class="acc-rec-type-head">' +
					'<div><div style="font-size:15.5px;font-weight:800;color:#0f172a;">' +
					esc(t.accessory_type) +
					'</div><div style="font-size:12px;color:#64748b;">' +
					esc(t.accessory_category || "-") +
					" · " +
					__("货位：{0}", [t.shelf_locations && t.shelf_locations.length ? t.shelf_locations.join(", ") : "未上架"]) +
					"</div></div>" +
					'<div class="acc-rec-badges">' +
					UI().statusPill(t.lifecycle_status) +
					arrivalBadgeHtml(t.item_arrived_complete, t.arrival_label) +
					"</div></div>" +
					'<div class="acc-rec-type-grid">' +
					'<div class="acc-rec-kv"><div class="acc-rec-kv-lbl">' +
					__("实收 / 订单") +
					'</div><div class="acc-rec-kv-val">' +
					esc(t.total_received_qty) +
					" / " +
					esc(t.order_qty) +
					" " +
					esc(t.uom) +
					"</div></div>" +
					'<div class="acc-rec-kv"><div class="acc-rec-kv-lbl">' +
					__("当前库存") +
					'</div><div class="acc-rec-kv-val">' +
					esc(t.total_stock_qty) +
					" " +
					esc(t.uom) +
					"</div></div>" +
					'<div class="acc-rec-kv"><div class="acc-rec-kv-lbl">' +
					__("质检状态") +
					'</div><div class="acc-rec-kv-val">' +
					UI().statusPill(t.qc_status) +
					"</div></div>" +
					'<div class="acc-rec-kv"><div class="acc-rec-kv-lbl">' +
					__("辅料卡") +
					'</div><div class="acc-rec-kv-val">' +
					UI().statusPill(t.trim_card_status) +
					"</div></div></div>" +
					catSummary +
					'<div style="border-top:1px dashed #e2e8f0;padding-top:6px;">' +
					recLinks +
					"</div></div>";
			});
		}

		$root.html(html);

		$root.find('[data-act="back"]').on("click", () => frappe.set_route("accessories-records"));
		$root.find('[data-act="go-qc"]').on("click", () => frappe.set_route("accessories-qc", po));
		$root.find('[data-act="go-card"]').on("click", () => {
			frappe
				.xcall("accessories_management.accessories_management.doctype.accessory_trim_card.accessory_trim_card.get_or_create_trim_card", {
					production_order: po,
				})
				.then((cardName) => frappe.set_route("Form", "Accessory Trim Card", cardName));
		});
		$root.find('[data-act="toggle-pp"]').on("click", function () {
			const nextVal = pp.arrived ? 0 : 1;
			$(this).prop("disabled", true);
			frappe
				.xcall("accessories_management.api.set_style_pp_line_arrived", {
					production_order: po,
					arrived: nextVal,
				})
				.then((updated) => {
					frappe.show_alert({
						message: nextVal ? __("已登记PP线到货") : __("已取消PP线"),
						indicator: nextVal ? "green" : "orange",
					});
					renderDetail(updated);
				})
				.catch(() => $(this).prop("disabled", false));
		});
		$root.find('[data-act="toggle-manual"]').on("click", function () {
			const nextVal = arr.manual_confirmed ? 0 : 1;
			frappe
				.xcall("accessories_management.api.set_style_manual_arrival_complete", {
					production_order: po,
					confirmed: nextVal,
				})
				.then((updated) => {
					frappe.show_alert({
						message: nextVal ? __("已记录人工确认辅料到齐") : __("已取消人工到齐确认"),
						indicator: nextVal ? "green" : "orange",
					});
					renderDetail(updated);
				});
		});
	}

	function loadDetail(po) {
		frappe
			.xcall("accessories_management.api.get_style_records_detail", { production_order: po })
			.then((detail) => renderDetail(detail));
	}

	function syncRoute() {
		const po = currentPoFromRoute();
		if (po) {
			loadDetail(po);
		} else {
			loadList();
		}
	}

	wrapper._syncAccRecords = syncRoute;
	syncRoute();
};

frappe.pages["accessories-records"].on_page_show = function (wrapper) {
	if (wrapper && typeof wrapper._syncAccRecords === "function") {
		wrapper._syncAccRecords();
	}
};
