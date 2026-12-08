frappe.pages["accessories-qc"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("辅料质检(按款号) Accessory QC"),
		single_column: true,
	});

	const UI = () => window.AccessoriesUI;
	UI().injectCommonStyles();

	if (!document.getElementById("acc-sqc-css")) {
		$("<style id='acc-sqc-css'>").html(`
.acc-sqc-wrap { display: flex; flex-direction: column; gap: 12px; padding: 8px 2px 28px; }
.acc-sqc-filters { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px;
	background: #fff; border: 1px solid #cbd5e1; border-radius: 12px; padding: 10px; }
.acc-sqc-style-card { border: 1px solid #cbd5e1; border-radius: 14px; background: #fff; padding: 13px 14px;
	cursor: pointer; display: flex; justify-content: space-between; align-items: flex-start; gap: 10px;
	box-shadow: 0 1px 3px rgba(15,23,42,0.05); transition: border-color 0.15s; }
.acc-sqc-style-card:hover { border-color: #16a34a; }
.acc-sqc-card { border: 1px solid #cbd5e1; border-radius: 14px; background: #fff; padding: 14px;
	display: flex; flex-direction: column; gap: 10px; box-shadow: 0 1px 3px rgba(15,23,42,0.05); }
.acc-sqc-card.is-pass { border-top: 3px solid #16a34a; }
.acc-sqc-card.is-fail { border-top: 3px solid #dc2626; }
.acc-sqc-card.is-wait { border-top: 3px solid #d97706; }
.acc-sqc-metrics { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; }
.acc-sqc-metric { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 7px 9px; }
.acc-sqc-metric-lbl { font-size: 11px; color: #64748b; }
.acc-sqc-metric-val { font-size: 14px; font-weight: 800; color: #0f172a; margin-top: 1px; }
.acc-sqc-def-list { display: flex; flex-direction: column; gap: 6px; }
.acc-sqc-def-row { display: flex; justify-content: space-between; align-items: center; gap: 8px;
	padding: 8px 10px; border-radius: 10px; background: #f8fafc; border: 1px solid #e2e8f0; }
.acc-sqc-thumb { width: 44px; height: 44px; object-fit: cover; border-radius: 8px; border: 1px solid #cbd5e1; cursor: pointer; flex-shrink: 0; }
@media (max-width: 991px) {
	.acc-sqc-metrics { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 640px) {
	.acc-sqc-filters { grid-template-columns: 1fr; }
}
		`).appendTo("head");
	}

	const $root = $('<div class="acc-sqc-wrap"></div>').appendTo(page.body);
	const state = {
		style_no: "",
		customer: "",
		qc_filter: "all",
		listData: null,
		workspaceData: null,
	};

	function esc(v) {
		return UI().escapeHtml(v);
	}

	function currentPoFromRoute() {
		const r = frappe.get_route ? frappe.get_route() : [];
		return r && r[0] === "accessories-qc" && r[1] ? decodeURIComponent(r[1]) : "";
	}

	function ensureListShell() {
		let $shell = $root.find(".acc-sqc-list-shell");
		if ($shell.length) return $shell;

		const filterOpts = [
			["all", __("质检进度：全部")],
			["pending", __("待检 / 进行中")],
			["wait_qa", __("待QA审核")],
			["done", __("全部合格")],
			["failed", __("含不合格")],
		]
			.map(
				(o) =>
					'<option value="' +
					o[0] +
					'"' +
					(state.qc_filter === o[0] ? " selected" : "") +
					">" +
					esc(o[1]) +
					"</option>"
			)
			.join("");

		$root.html(
			'<div class="acc-sqc-list-shell" style="display:flex;flex-direction:column;gap:12px;">' +
				'<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;">' +
				'<div style="font-size:13px;color:#475569;" data-list-count></div>' +
				'<button type="button" class="btn btn-sm btn-default" data-act="raw-qi">' +
				__("单据明细列表") +
				"</button></div>" +
				'<div class="acc-sqc-filters">' +
				'<input type="search" class="form-control input-sm" data-flt="style_no" placeholder="' +
				__("搜索款号 / 生产单...") +
				'" value="' +
				esc(state.style_no) +
				'">' +
				'<select class="form-control input-sm" data-flt="customer"><option value="">' +
				__("全部客户") +
				"</option></select>" +
				'<select class="form-control input-sm" data-flt="qc_filter">' +
				filterOpts +
				"</select></div>" +
				'<div class="acc-sqc-list-body"></div></div>'
		);

		$shell = $root.find(".acc-sqc-list-shell");
		$shell.find('[data-act="raw-qi"]').on("click", () => frappe.set_route("List", "Accessory Quality Inspection"));
		let timer = null;
		$shell.find('[data-flt="style_no"]').on("input", function () {
			state.style_no = this.value || "";
			clearTimeout(timer);
			timer = setTimeout(loadStyleList, 250);
		});
		$shell.find('select[data-flt]').on("change", function () {
			state[$(this).attr("data-flt")] = this.value || "";
			loadStyleList();
		});
		$shell.find(".acc-sqc-list-body").on("click", ".acc-sqc-style-card", function () {
			const po = $(this).attr("data-po");
			if (po) frappe.set_route("accessories-qc", po);
		});
		return $shell;
	}

	function renderStyleList() {
		const data = state.listData || { styles: [], filters: { customers: [] } };
		const styles = data.styles || [];
		const customers = (data.filters && data.filters.customers) || [];
		const $shell = ensureListShell();

		$shell.find("[data-list-count]").html(__("已到货待检/已检款号：<b>{0}</b>", [styles.length]));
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
		$shell.find('select[data-flt="qc_filter"]').val(state.qc_filter);

		let bodyHtml = "";
		if (!styles.length) {
			bodyHtml =
				'<div class="acc-card" style="text-align:center;padding:28px;color:#64748b;">' +
				__("暂无已收到辅料的款号") +
				"</div>";
		} else {
			bodyHtml = '<div style="display:flex;flex-direction:column;gap:10px;">';
			styles.forEach((s) => {
				bodyHtml +=
					'<div class="acc-sqc-style-card" data-po="' +
					esc(s.production_order) +
					'">' +
					'<div style="min-width:0;flex:1;">' +
					'<div style="font-size:16px;font-weight:800;color:#0f172a;">' +
					esc(s.style_no || s.production_order) +
					"</div>" +
					'<div style="font-size:12.5px;color:#475569;margin-top:2px;">' +
					esc(s.production_order) +
					" · " +
					esc(s.customer || "-") +
					" · " +
					__("订单 {0} 件", [s.order_qty || 0]) +
					"</div>" +
					'<div style="font-size:12px;color:#334155;margin-top:4px;">' +
					__("共 {0} 项：合格 {1} · 待QA {2} · 待检 {3} · 不合格 {4}", [
						s.total_items || 0,
						s.passed_count || 0,
						s.wait_qa_count || 0,
						s.pending_count || 0,
						s.failed_count || 0,
					]) +
					"</div>" +
					'<div style="font-size:11.5px;color:#64748b;margin-top:3px;">' +
					esc((s.type_names || []).join(" · ")) +
					"</div></div>" +
					'<div style="display:flex;flex-direction:column;align-items:flex-end;gap:5px;flex-shrink:0;">' +
					UI().statusPill(s.overall_qc_status) +
					'<span class="acc-pill ' +
					(s.is_arrived_complete ? "green" : "gray") +
					'">' +
					esc(s.arrival_label || "未齐") +
					"</span></div></div>";
			});
			bodyHtml += "</div>";
		}

		$shell.find(".acc-sqc-list-body").html(bodyHtml);
	}

	function loadStyleList() {
		frappe
			.xcall("accessories_management.api.get_style_qc_list", {
				customer: state.customer,
				style_no: state.style_no,
				qc_filter: state.qc_filter,
			})
			.then((res) => {
				state.listData = res;
				if (!currentPoFromRoute()) renderStyleList();
			});
	}

	function findEntry(inspName) {
		const items = state.workspaceData && Array.isArray(state.workspaceData.items) ? state.workspaceData.items : [];
		return items.find((it) => it.inspection && it.inspection.name === inspName) || null;
	}

	function patchInspection(updatedInsp) {
		if (!updatedInsp || !state.workspaceData || !Array.isArray(state.workspaceData.items)) {
			const po = currentPoFromRoute();
			if (po) loadWorkspace(po);
			return;
		}
		const entry = state.workspaceData.items.find((it) => it.inspection && it.inspection.name === updatedInsp.name);
		if (entry) {
			entry.inspection = updatedInsp;
			renderWorkspace(state.workspaceData);
		} else {
			const po = currentPoFromRoute();
			if (po) loadWorkspace(po);
		}
	}

	function openAqlEditDialog(insp, po) {
		const origLevel = insp.inspection_level || "II";
		const origLot = Number(insp.lot_qty || 0);
		const origSample = Number(insp.sample_size || 0);
		const dlg = new frappe.ui.Dialog({
			title: __("调整 AQL 抽检参数 · {0}", [insp.accessory_type]),
			fields: [
				{
					fieldtype: "Select",
					fieldname: "inspection_level",
					label: __("检验水平"),
					options: "I\nII\nIII",
					default: origLevel,
				},
				{ fieldtype: "Int", fieldname: "lot_qty", label: __("检验批量"), default: origLot },
				{ fieldtype: "Int", fieldname: "sample_size", label: __("抽检样本量(0=按AQL)"), default: origSample },
				{ fieldtype: "Float", fieldname: "aql_major", label: "AQL Major", default: insp.aql_major || 2.5 },
				{ fieldtype: "Float", fieldname: "aql_minor", label: "AQL Minor", default: insp.aql_minor || 4.0 },
			],
			primary_action_label: __("保存并重算"),
			primary_action(vals) {
				const levelChanged = String(vals.inspection_level || "II") !== String(origLevel);
				const lotChanged = Number(vals.lot_qty || 0) !== origLot;
				const sampleManuallyChanged = Number(vals.sample_size || 0) !== origSample;
				const effectiveSample = (levelChanged || lotChanged) && !sampleManuallyChanged ? 0 : vals.sample_size;
				frappe
					.xcall("accessories_management.api.update_inspection_plan", {
						inspection_name: insp.name,
						inspection_level: vals.inspection_level,
						lot_qty: vals.lot_qty,
						sample_size: effectiveSample,
						aql_major: vals.aql_major,
						aql_minor: vals.aql_minor,
					})
					.then((updatedInsp) => {
						dlg.hide();
						patchInspection(updatedInsp);
					});
			},
		});
		dlg.onhide = () => setTimeout(() => dlg.$wrapper && dlg.$wrapper.remove(), 250);
		dlg.show();
	}

	function renderWorkspace(data) {
		const h = data.header || {};
		const arr = data.arrival_summary || {};
		const items = data.items || [];
		const po = h.production_order || "";

		let html =
			'<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;">' +
			'<button type="button" class="btn btn-sm btn-default" data-act="back">' +
			__("← 返回待检款号") +
			"</button>" +
			'<div style="display:flex;flex-wrap:wrap;gap:8px;">' +
			'<button type="button" class="btn btn-sm btn-default" data-act="go-records">' +
			__("款号辅料记录") +
			"</button>" +
			'<button type="button" class="btn btn-sm btn-primary" data-act="export-pdf" style="display:inline-flex;align-items:center;gap:5px;">' +
			'<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path><polyline points="14 2 14 8 20 8"></polyline><line x1="16" y1="13" x2="8" y2="13"></line><line x1="16" y1="17" x2="8" y2="17"></line></svg>' +
			"<span>" +
			__("导出 A4 辅料检验报告") +
			"</span></button></div></div>";

		html +=
			'<div class="acc-card" style="background:#f8fafc;">' +
			'<div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px;">' +
			'<div><div style="font-size:18px;font-weight:800;color:#0f172a;">' +
			esc(h.style_no || po) +
			'</div><div style="font-size:12.5px;color:#475569;margin-top:2px;">' +
			esc(po) +
			" · " +
			esc(h.customer || "-") +
			" · " +
			__("订单数 {0} 件", [h.order_qty || 0]) +
			" · " +
			__("共 {0} 项已收辅料", [items.length]) +
			"</div></div>" +
			'<div style="display:flex;flex-direction:column;align-items:flex-end;gap:4px;">' +
			'<span class="acc-pill ' +
			(data.all_completed ? "green" : "amber") +
			'">' +
			(data.all_completed ? __("全部检验完结") : __("分项检验中")) +
			"</span>" +
			'<span class="acc-pill ' +
			(arr.is_arrived_complete ? "green" : "gray") +
			'">' +
			esc(arr.arrival_label || "未齐") +
			"</span></div></div></div>";

		if (!items.length) {
			html +=
				'<div class="acc-card" style="text-align:center;color:#64748b;">' +
				__("该款号尚未收到辅料，请先在辅料接收单确认收货") +
				"</div>";
		} else {
			items.forEach((entry) => {
				const rec = entry.record || {};
				const insp = entry.inspection;
				const status = (insp && insp.inspection_status) || rec.qc_status || "待检验";
				const verdict = (insp && insp.qc_verdict) || "-";
				const cardCls = ["合格", "特采放行"].includes(status)
					? "is-pass"
					: status === "不合格"
					? "is-fail"
					: "is-wait";

				html +=
					'<div class="acc-sqc-card ' +
					cardCls +
					'">' +
					'<div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;">' +
					'<div><div style="font-size:16px;font-weight:800;color:#0f172a;">' +
					esc(rec.accessory_type) +
					'</div><div style="font-size:12px;color:#64748b;">' +
					esc(rec.accessory_category || "-") +
					" · " +
					esc(rec.spec_note || "标准") +
					" · 第 " +
					esc(rec.batch_no || 1) +
					" 批" +
					(insp
						? ' · <a href="/desk/accessory-quality-inspection/' +
						  encodeURIComponent(insp.name) +
						  '">' +
						  esc(insp.name) +
						  "</a>"
						: "") +
					"</div></div>" +
					'<div style="display:flex;flex-wrap:wrap;gap:5px;justify-content:flex-end;">' +
					UI().statusPill(verdict) +
					UI().statusPill(status) +
					"</div></div>";

				if (insp) {
					html +=
						'<div class="acc-sqc-metrics">' +
						'<div class="acc-sqc-metric"><div class="acc-sqc-metric-lbl">' +
						__("来料 / AQL抽检") +
						'</div><div class="acc-sqc-metric-val">' +
						esc(insp.lot_qty) +
						" / " +
						esc(insp.sample_size) +
						"</div></div>" +
						'<div class="acc-sqc-metric"><div class="acc-sqc-metric-lbl">' +
						__("Major (含Crit) / Ac·Re") +
						'</div><div class="acc-sqc-metric-val">' +
						esc((insp.critical_count || 0) + (insp.major_count || 0)) +
						" / " +
						esc(insp.ac_major) +
						"·" +
						esc(insp.re_major) +
						"</div></div>" +
						'<div class="acc-sqc-metric"><div class="acc-sqc-metric-lbl">' +
						__("Minor / Ac·Re") +
						'</div><div class="acc-sqc-metric-val">' +
						esc(insp.minor_count || 0) +
						" / " +
						esc(insp.ac_minor) +
						"·" +
						esc(insp.re_minor) +
						"</div></div>" +
						'<div class="acc-sqc-metric"><div class="acc-sqc-metric-lbl">' +
						__("疵品件 / 疵点数") +
						'</div><div class="acc-sqc-metric-val">' +
						esc(insp.total_defective_pcs || 0) +
						" / " +
						esc(insp.total_defect_points || 0) +
						"</div></div></div>";

					const defs = insp.defect_log || [];
					if (defs.length) {
						html += '<div class="acc-sqc-def-list">';
						defs.forEach((d) => {
							html +=
								'<div class="acc-sqc-def-row">' +
								'<div style="display:flex;align-items:center;gap:8px;min-width:0;flex:1;">' +
								(d.photo
									? '<img class="acc-sqc-thumb" src="' + esc(d.photo) + '" data-photo="' + esc(d.photo) + '">'
									: "") +
								'<div style="min-width:0;flex:1;">' +
								'<div style="font-size:13px;font-weight:700;color:#0f172a;">#' +
								esc(d.item_no) +
								" · " +
								esc(d.defect_name_zh || d.defect_name || d.defect) +
								" " +
								UI().statusPill(d.category) +
								"</div>" +
								(d.defect_name_en || d.defect_name_km
									? '<div style="font-size:11px;color:#475569;">' +
									  esc([d.defect_name_en, d.defect_name_km].filter(Boolean).join(" · ")) +
									  "</div>"
									: "") +
								'<div style="font-size:11.5px;color:#64748b;">' +
								__("疵品 {0} 件 · 疵点 {1} 点", [d.qty || 1, d.defect_qty || 1]) +
								(d.remark ? " · " + esc(d.remark) : "") +
								"</div></div></div>";
							if (status === "草稿" && data.can_qc && !d.__local_photo) {
								html +=
									'<button type="button" class="btn btn-xs btn-default" data-del-row="' +
									esc(d.name) +
									'" data-insp="' +
									esc(insp.name) +
									'">×</button>';
							}
							html += "</div>";
						});
						html += "</div>";
					}

					html += '<div class="acc-actions">';
					if (status === "草稿" && data.can_qc) {
						html +=
							'<button type="button" class="btn btn-primary" data-add-defect="' +
							esc(insp.name) +
							'" data-atype="' +
							esc(rec.accessory_type) +
							'" data-acat="' +
							esc(rec.accessory_category || "") +
							'">' +
							__("+ 添加疵品") +
							"</button>" +
							'<button type="button" class="btn btn-default" data-edit-aql="' +
							esc(insp.name) +
							'">' +
							__("调整 AQL") +
							"</button>" +
							'<button type="button" class="btn btn-success" data-qc-sign="' +
							esc(insp.name) +
							'">' +
							__("QC 签名提交") +
							"</button>";
					} else if (status === "待QA审核" && data.can_qa) {
						html +=
							'<button type="button" class="btn btn-success" data-qa-act="通过" data-insp="' +
							esc(insp.name) +
							'">' +
							__("QA 审核通过") +
							"</button>" +
							'<button type="button" class="btn btn-danger" data-qa-act="不合格" data-insp="' +
							esc(insp.name) +
							'">' +
							__("判定不合格") +
							"</button>" +
							'<button type="button" class="btn btn-primary" data-qa-act="特采放行" data-insp="' +
							esc(insp.name) +
							'">' +
							__("特采放行") +
							"</button>" +
							'<button type="button" class="btn btn-default" data-qa-act="退回重检" data-insp="' +
							esc(insp.name) +
							'">' +
							__("退回重检") +
							"</button>";
					}
					html += "</div>";
				}
				html += "</div>";
			});
		}

		$root.html(html);

		$root.find('[data-act="back"]').on("click", () => frappe.set_route("accessories-qc"));
		$root.find('[data-act="go-records"]').on("click", () => frappe.set_route("accessories-records", po));
		$root.find('[data-act="export-pdf"]').on("click", () => {
			window.open(
				"/api/method/accessories_management.api.download_style_qc_report_pdf?production_order=" +
					encodeURIComponent(po),
				"_blank"
			);
		});

		$root.find("[data-photo]").on("click", function () {
			const src = $(this).attr("data-photo");
			if (!src) return;
			// 公用照片弹窗：同一张检验单的疵点照片之间左右切换（按钮 / 键盘 / 手机左右滑）
			if (window.ErpCamera && window.ErpCamera.openGallery) {
				const $all = $(this).closest(".acc-sqc-def-list").find("[data-photo]");
				const items = $all.toArray().map((el) => {
					const $row = $(el).closest(".acc-sqc-def-row");
					const lines = ($row.text() || "").trim().split(/\n+/);
					return { url: $(el).attr("data-photo"), title: $row.find("div[style*='font-weight:700']").first().text().trim() || lines[0] || "" };
				});
				window.ErpCamera.openGallery(items, Math.max(0, $all.index(this)), { title: __("疵点照片") });
				return;
			}
			const d = new frappe.ui.Dialog({
				title: __("疵点照片"),
				fields: [{ fieldtype: "HTML", fieldname: "img" }],
			});
			d.fields_dict.img.$wrapper.html(
				'<div style="text-align:center;"><img src="' + esc(src) + '" style="max-width:100%;max-height:70vh;border-radius:8px;"></div>'
			);
			d.onhide = () => setTimeout(() => d.$wrapper && d.$wrapper.remove(), 250);
			d.show();
		});

		$root.find("[data-add-defect]").on("click", function () {
			const inspName = $(this).attr("data-add-defect");
			const atype = $(this).attr("data-atype");
			const acat = $(this).attr("data-acat");
			UI().openTrilingualDefectFlow({
				title: __("添加疵品 · {0}", [atype]),
				defects: data.active_defects || [],
				accessoryType: atype,
				accessoryCategory: acat,
				doctype: "Accessory Quality Inspection",
				docname: inspName,
				// 照片后台上传：先用本地照片在列表里显示这条疵点（虚线闪烁=上传中），保存成功后换成服务器数据，底部只提示一次「已保存」
				onPreview(payload) {
					const entry = findEntry(inspName);
					if (!entry) return;
					entry.inspection.defect_log = (entry.inspection.defect_log || []).concat([{
						__local_photo: payload.photo,
						item_no: "…",
						defect: payload.defect.name,
						defect_name_zh: payload.defect.defect_name_zh,
						defect_name_en: payload.defect.defect_name_en,
						defect_name_km: payload.defect.defect_name_km,
						category: payload.defect.category,
						qty: payload.qty,
						defect_qty: payload.defect_qty,
						photo: payload.photo,
						remark: payload.remark,
					}]);
					renderWorkspace(state.workspaceData);
				},
				onFailed(payload) {
					const entry = findEntry(inspName);
					if (!entry) return;
					entry.inspection.defect_log = (entry.inspection.defect_log || []).filter((d) => d.__local_photo !== payload.photo);
					renderWorkspace(state.workspaceData);
				},
				onSave(payload) {
					return frappe
						.xcall("accessories_management.api.add_inspection_defect", {
							inspection_name: inspName,
							defect: payload.defect.name,
							qty: payload.qty,
							defect_qty: payload.defect_qty,
							photo: payload.photo || "",
							remark: payload.remark || "",
						})
						.then((updatedInsp) => {
							// 带照片时由拍照模块统一提示「已保存」；跳过拍照时这里提示
							if (!payload.photo) frappe.show_alert({ message: __("已保存"), indicator: "green" }, 1);
							patchInspection(updatedInsp);
						});
				},
			});
		});

		$root.find("[data-del-row]").on("click", function () {
			const inspName = $(this).attr("data-insp");
			const rowName = $(this).attr("data-del-row");
			frappe
				.xcall("accessories_management.api.delete_inspection_defect", {
					inspection_name: inspName,
					row_name: rowName,
				})
				.then((updatedInsp) => patchInspection(updatedInsp));
		});

		$root.find("[data-edit-aql]").on("click", function () {
			const inspName = $(this).attr("data-edit-aql");
			const entry = items.find((it) => it.inspection && it.inspection.name === inspName);
			if (entry && entry.inspection) openAqlEditDialog(entry.inspection, po);
		});

		$root.find("[data-qc-sign]").on("click", function () {
			const inspName = $(this).attr("data-qc-sign");
			UI()
				.openSignaturePad({
					title: __("QC 检验签名提交"),
					askSignerName: true,
					defaultSignerName: frappe.session.user_fullname || "",
					filePrefix: "acc_qc_sig",
					doctype: "Accessory Quality Inspection",
					docname: inspName,
				})
				.then((sig) =>
					frappe.xcall(
						"accessories_management.accessories_management.doctype.accessory_quality_inspection.accessory_quality_inspection.submit_qc_inspection",
						{ name: inspName, signature_url: sig.file_url, signer_name: sig.signer_name || "" }
					)
				)
				.then(() => {
					frappe.show_alert({ message: __("已提交 QA 审核"), indicator: "green" });
					loadWorkspace(po);
				})
				.catch((e) => {
					if (e && e.message === "cancelled") return;
				});
		});

		$root.find("[data-qa-act]").on("click", function () {
			const inspName = $(this).attr("data-insp");
			const decision = $(this).attr("data-qa-act");
			if (decision === "退回重检") {
				frappe.prompt(
					[{ fieldtype: "Small Text", fieldname: "remarks", label: __("退回重检原因"), reqd: 1 }],
					(vals) => {
						frappe
							.xcall(
								"accessories_management.accessories_management.doctype.accessory_quality_inspection.accessory_quality_inspection.qa_review_inspection",
								{ name: inspName, decision: decision, qa_remarks: vals.remarks }
							)
							.then(() => loadWorkspace(po));
					},
					__("退回重检")
				);
				return;
			}
			UI()
				.openSignaturePad({
					title: __("QA 审核签名 ({0})", [decision]),
					askSignerName: true,
					defaultSignerName: frappe.session.user_fullname || "",
					askRemarks: true,
					remarksRequired: decision === "特采放行",
					filePrefix: "acc_qa_sig",
					doctype: "Accessory Quality Inspection",
					docname: inspName,
				})
				.then((sig) =>
					frappe.xcall(
						"accessories_management.accessories_management.doctype.accessory_quality_inspection.accessory_quality_inspection.qa_review_inspection",
						{
							name: inspName,
							decision: decision,
							signature_url: sig.file_url,
							qa_remarks: sig.remarks || "",
							signer_name: sig.signer_name || "",
						}
					)
				)
				.then(() => {
					frappe.show_alert({ message: __("QA 审核完成"), indicator: "green" });
					loadWorkspace(po);
				})
				.catch((e) => {
					if (e && e.message === "cancelled") return;
				});
		});
	}

	function loadWorkspace(po) {
		frappe
			.xcall("accessories_management.api.get_style_qc_workspace", { production_order: po })
			.then((res) => {
				state.workspaceData = res;
				renderWorkspace(res);
			});
	}

	function syncRoute() {
		const po = currentPoFromRoute();
		if (po) {
			loadWorkspace(po);
		} else {
			state.workspaceData = null;
			loadStyleList();
		}
	}

	wrapper._syncAccQc = syncRoute;
	syncRoute();
};

frappe.pages["accessories-qc"].on_page_show = function (wrapper) {
	if (wrapper && typeof wrapper._syncAccQc === "function") {
		wrapper._syncAccQc();
	}
};
