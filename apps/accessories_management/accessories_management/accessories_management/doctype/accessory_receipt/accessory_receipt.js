(function () {
	"use strict";
	if (window.__acc_receipt_form_loaded) return;
	window.__acc_receipt_form_loaded = true;

	const UI = () => window.AccessoriesUI;
	const CUSTOM_TYPE_CATEGORY = "五金与辅料";

	function parseRows(value) {
		if (Array.isArray(value)) return value;
		try {
			const parsed = JSON.parse(value || "[]");
			return Array.isArray(parsed) ? parsed.filter((row) => row && typeof row === "object") : [];
		} catch (e) {
			return [];
		}
	}

	function parseCategoryRows(value) {
		return parseRows(value).map((r) => ({
			po: String(r.po || ""),
			label: String(r.label || ""),
			qty: Math.max(0, parseInt(r.qty || 0, 10) || 0),
		}));
	}

	function resolveSizeSplitPolicy(typeName, meta) {
		if (meta && meta.size_split_policy) return meta.size_split_policy;
		const name = String(typeName || "");
		if (name.includes("尺码")) return "必须分码";
		if (/洗水|洗标|吊牌|挂牌|贴纸|po唛/i.test(name)) return "可选分码";
		return "不分码";
	}

	// 多款共用: split total by each style's order qty (largest remainder); evenly if none known.
	function allocateByOrderQty(total, weights) {
		const w = (weights || []).map((x) => Math.max(0, parseInt(x || 0, 10) || 0));
		const n = w.length;
		if (!n) return [];
		const sum = w.reduce((a, b) => a + b, 0);
		const base = sum > 0 ? w : w.map(() => 1);
		const baseSum = sum > 0 ? sum : n;
		const shares = base.map((x) => Math.floor((total * x) / baseSum));
		const order = base
			.map((x, i) => ({ i, r: (total * x) % baseSum }))
			.sort((a, b) => b.r - a.r || a.i - b.i);
		let left = total - shares.reduce((a, b) => a + b, 0);
		for (let k = 0; k < order.length && left > 0; k++, left--) shares[order[k].i] += 1;
		return shares;
	}

	// 多款共用: how far the received total falls short of the styles' order qty.
	function sharedShortage(picks) {
		const rows = (picks || []).map((p) => {
			const orderQty = Math.max(0, parseInt(p.order_qty || 0, 10) || 0);
			const qty = Math.max(0, parseInt(p.qty || 0, 10) || 0);
			return { name: p.style_no || p.production_order, order_qty: orderQty, qty, short: Math.max(0, orderQty - qty) };
		});
		const orderTotal = rows.reduce((a, r) => a + r.order_qty, 0);
		const total = rows.reduce((a, r) => a + r.qty, 0);
		return { order_total: orderTotal, total, short: Math.max(0, orderTotal - total), rows };
	}

	function shortageHtml(info) {
		let html = "订单合计 " + info.order_total + "，实收 " + info.total + '，<b style="color:#dc2626;">少 ' + info.short + "</b>";
		const lines = info.rows
			.filter((r) => r.short > 0)
			.map((r) => UI().escapeHtml(r.name) + "：订单 " + r.order_qty + "，分到 " + r.qty + "，少 " + r.short);
		if (lines.length) html += "<br>" + lines.join("<br>");
		return html;
	}

	function clearMutuallyExclusiveModes(row, keepMode) {
		if (keepMode !== "breakdown") {
			row.use_category_breakdown = 0;
			row.category_breakdown_json = "";
		}
		if (keepMode !== "size") {
			row.size_split = "不分码";
			row.size_run = "";
			row.size_qtys_json = "";
			row.size_total_qty = 0;
		}
		if (keepMode !== "shared") {
			row.shared_receipt = 0;
			row.shared_total_qty = 0;
			row.shared_styles_json = "";
		}
	}

	function computeVariance(docQty, recQty) {
		const dq = Math.max(0, parseInt(docQty || 0, 10) || 0);
		const rq = Math.max(0, parseInt(recQty || 0, 10) || 0);
		const diff = rq - dq;
		return {
			diff,
			status: rq === 0 ? "未到货" : diff === 0 ? "齐数" : diff < 0 ? "短缺" : "超收",
			color: rq === 0 ? "#64748b" : diff < 0 ? "#dc2626" : diff > 0 ? "#15803d" : "#0f172a",
			label: rq === 0 ? "未到货" : diff === 0 ? "齐数 (0)" : diff > 0 ? "超收 +" + diff : "短缺 " + diff,
		};
	}

	function syncRowVariance(row) {
		const v = computeVariance(row.doc_qty, row.received_qty);
		row.variance_qty = v.diff;
		row.variance_status = v.status;
		return v;
	}

	function openSizeDialog(frm, idx) {
		const row = (frm.doc.items || [])[idx];
		if (!row) return;
		const current = parseRows(row.size_qtys_json).map((r) => ({ size: r.size, qty: Number(r.qty || 0) }));
		let sizeRows = current;
		let loadedRun = "";
		let dlg = null;
		const typeMeta = ((frm.__acc_po_cache && frm.__acc_po_cache.data && frm.__acc_po_cache.data.accessory_types) || []).find(
			(t) => t.type_name === row.accessory_type
		) || {};
		const mustSplit = resolveSizeSplitPolicy(row.accessory_type, typeMeta) === "必须分码";

		function handleSizeRunChange() {
			if (!dlg) return;
			const selectedRun = String(dlg.get_value("size_run") || "").trim();
			if (!selectedRun) {
				loadedRun = "";
				sizeRows = [];
				paintSizes();
				return;
			}
			if (selectedRun === loadedRun && sizeRows.length) return;
			loadedRun = selectedRun;
			sizeRows = [];
			loadRun(selectedRun);
		}

		dlg = new frappe.ui.Dialog({
			title: __("尺码分码数量 - {0}", [row.accessory_type]),
			size: "large",
			fields: [
				{
					fieldtype: "Link",
					fieldname: "size_run",
					label: __("分码方案"),
					options: "Accessory Size Run",
					default: row.size_run || "",
					placeholder: __("点击下拉选择分码方案"),
					reqd: 1,
					get_query: () => ({ filters: { is_active: 1 } }),
					onchange: handleSizeRunChange,
				},
				{ fieldtype: "HTML", fieldname: "qtys_html" },
				{ fieldtype: "HTML", fieldname: "total_html" },
			],
			primary_action_label: __("保存分码"),
			primary_action(values) {
				const rows = [];
				dlg.fields_dict.qtys_html.$wrapper.find("input[data-size]").each(function () {
					rows.push({
						size: $(this).attr("data-size"),
						qty: Math.max(0, parseInt($(this).val() || 0, 10) || 0),
					});
				});
				const total = rows.reduce((sum, r) => sum + r.qty, 0);
				if (!rows.length) {
					frappe.msgprint(__("请选择分码方案"));
					return;
				}
				if (!total) {
					frappe.msgprint(__("请至少填写一个尺码的数量"));
					return;
				}
				clearMutuallyExclusiveModes(row, "size");
				row.size_split = "分码";
				row.size_run = values.size_run;
				row.size_qtys_json = JSON.stringify(rows);
				row.size_total_qty = total;
				row.received_qty = total;
				if (!Number(row.doc_qty || 0)) row.doc_qty = total;
				syncRowVariance(row);
				frm.refresh_field("items");
				frm.dirty();
				dlg.hide();
				renderReceiptPanel(frm);
			},
		});

		function paintTotal() {
			const total = (dlg.fields_dict.qtys_html.$wrapper.find("input[data-size]") || [])
				.toArray()
				.reduce((sum, el) => sum + Math.max(0, parseInt($(el).val() || 0, 10) || 0), 0);
			dlg.fields_dict.total_html.$wrapper.html(
				'<div style="padding:8px 0;font-weight:700;">合计：' + total + " PCS</div>"
			);
		}

		function paintSizes() {
			const existing = {};
			sizeRows.forEach((r) => {
				existing[r.size] = Number(r.qty || 0);
			});
			const sizeKeys = Object.keys(existing);
			if (!sizeKeys.length) {
				dlg.fields_dict.qtys_html.$wrapper.html(
					'<div style="color:#64748b;padding:8px 0;font-size:13px;">请先在上方下拉选择分码方案</div>'
				);
				paintTotal();
				return;
			}
			let html = '<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(110px,1fr));gap:8px;">';
			sizeKeys.forEach((size) => {
				html +=
					'<label style="display:flex;flex-direction:column;gap:4px;font-size:12px;color:#475569;">' +
					UI().escapeHtml(size) +
					'<input type="number" min="0" class="form-control input-sm" data-size="' +
					UI().escapeHtml(size) +
					'" value="' +
					existing[size] +
					'"></label>';
			});
			html += "</div>";
			dlg.fields_dict.qtys_html.$wrapper.html(html);
			paintTotal();
		}

		function loadRun(name) {
			if (!name) return;
			frappe
				.xcall(
					"accessories_management.accessories_management.doctype.accessory_receipt.accessory_receipt.get_size_run",
					{ run_name: name }
				)
				.then((sizes) => {
					const existing = {};
					sizeRows.forEach((r) => {
						existing[r.size] = Number(r.qty || 0);
					});
					sizeRows = sizes.map((s) => ({ size: s.size, qty: existing[s.size] || 0 }));
					paintSizes();
				});
		}

		if (dlg.fields_dict.size_run.$input) {
			dlg.fields_dict.size_run.$input.on("change awesomplete-selectcomplete", handleSizeRunChange);
		}
		dlg.show();
		paintSizes();
		if (row.size_run) {
			loadedRun = row.size_run;
			loadRun(row.size_run);
		}
		dlg.$wrapper.on("input", "input[data-size]", paintTotal);
		dlg.onhide = () => setTimeout(() => dlg.$wrapper && dlg.$wrapper.remove(), 250);
		if (!mustSplit) {
			dlg.$wrapper.find(".modal-footer").prepend(
				'<button type="button" class="btn btn-default btn-sm" id="acc-size-nosplit">改为不分码</button>'
			);
			dlg.$wrapper.find("#acc-size-nosplit").on("click", () => {
			row.size_split = "不分码";
			row.size_run = "";
			row.size_qtys_json = "";
			row.size_total_qty = 0;
			frm.refresh_field("items");
			frm.dirty();
				dlg.hide();
				renderReceiptPanel(frm);
			});
		}
	}

	function openSharedDialog(frm, idx) {
		const row = (frm.doc.items || [])[idx];
		if (!row) return;
		const selected = {};
		parseRows(row.shared_styles_json).forEach((s) => {
			selected[s.production_order] = { style_no: s.style_no, order_qty: s.order_qty, qty: s.qty };
		});
		if (!Object.keys(selected).length && frm.doc.production_order) {
			selected[frm.doc.production_order] = {
				style_no: frm.doc.style_no,
				order_qty: frm.doc.order_qty,
				qty: 0,
			};
		}

		const dlg = new frappe.ui.Dialog({
			title: __("多款共用 - {0}", [row.accessory_type]),
			size: "large",
			fields: [
				{ fieldtype: "Data", fieldname: "search", label: __("搜索款号 / 生产单号") },
				{ fieldtype: "HTML", fieldname: "picker_html" },
				{ fieldtype: "Section Break" },
				{ fieldtype: "Int", fieldname: "doc_qty", label: __("单据数量"), default: Number(row.doc_qty || 0) },
				{ fieldtype: "Column Break" },
				{
					fieldtype: "Int",
					fieldname: "received_qty",
					label: __("实收数量"),
					default: Number(row.shared_total_qty || row.received_qty || 0),
					description: __("单据数量、实收数量按各款订单数比例分配"),
				},
				{ fieldtype: "Section Break" },
				{ fieldtype: "HTML", fieldname: "alloc_html" },
			],
			primary_action_label: __("保存共用信息"),
			primary_action() {
				const picks = collectPicks();
				const total = Math.max(0, parseInt(dlg.get_value("received_qty") || 0, 10) || 0);
				const docTotal = Math.max(0, parseInt(dlg.get_value("doc_qty") || 0, 10) || 0) || total;
				if (!picks.length) {
					frappe.msgprint(__("请至少勾选一个款号"));
					return;
				}
				if (!total) {
					frappe.msgprint(__("请填写实收数量"));
					return;
				}
				const shares = allocateByOrderQty(
					total,
					picks.map((p) => p.order_qty)
				);
				picks.forEach((p, i) => {
					p.qty = shares[i];
				});
				const shortage = sharedShortage(picks);
				clearMutuallyExclusiveModes(row, "shared");
				row.shared_receipt = 1;
				row.shared_total_qty = total;
				row.shared_styles_json = JSON.stringify(picks);
				row.doc_qty = docTotal;
				row.received_qty = total;
				syncRowVariance(row);
				frm.refresh_field("items");
				frm.dirty();
				dlg.hide();
				renderReceiptPanel(frm);
				if (shortage.short > 0) {
					frappe.msgprint({
						title: __("实收不够分"),
						indicator: "orange",
						message: shortageHtml(shortage),
					});
				}
			},
		});

		function collectPicks() {
			return Object.keys(selected).map((po) => ({
				production_order: po,
				style_no: selected[po].style_no || "",
				order_qty: Number(selected[po].order_qty || 0),
				qty: 0,
			}));
		}

		function paintAlloc() {
			const $w = dlg.fields_dict.alloc_html && dlg.fields_dict.alloc_html.$wrapper;
			if (!$w) return;
			const picks = collectPicks();
			const total = Math.max(0, parseInt(dlg.get_value("received_qty") || 0, 10) || 0);
			if (!picks.length || !total) {
				$w.html("");
				return;
			}
			const shares = allocateByOrderQty(
				total,
				picks.map((p) => p.order_qty)
			);
			picks.forEach((p, i) => {
				p.qty = shares[i];
			});
			const info = sharedShortage(picks);
			let html =
				'<div style="font-size:12px;border:1px solid #e2e8f0;border-radius:8px;padding:8px;background:#f8fafc;">' +
				'<div style="font-weight:700;margin-bottom:4px;">分配预览（按订单数比例）</div>';
			info.rows.forEach((r) => {
				html +=
					'<div style="display:flex;gap:10px;flex-wrap:wrap;">' +
					'<span style="min-width:90px;font-weight:600;">' +
					UI().escapeHtml(r.name) +
					"</span><span>订单 " +
					r.order_qty +
					"</span><span>分到 " +
					r.qty +
					"</span>" +
					(r.short > 0 ? '<span style="color:#dc2626;font-weight:700;">少 ' + r.short + "</span>" : "") +
					"</div>";
			});
			if (info.short > 0) {
				html +=
					'<div style="margin-top:6px;color:#dc2626;font-weight:700;">实收不够分：订单合计 ' +
					info.order_total +
					"，实收 " +
					info.total +
					"，少 " +
					info.short +
					"</div>";
			}
			html += "</div>";
			$w.html(html);
		}

		function paint() {
			const kw = (dlg.get_value("search") || "").toLowerCase();
			frappe
				.xcall(
					"accessories_management.accessories_management.doctype.accessory_receipt.accessory_receipt.get_shared_style_options",
					{ txt: kw, limit: 40 }
				)
				.then((rows) => {
					let html = '<div style="max-height:42vh;overflow:auto;border:1px solid #e2e8f0;border-radius:8px;padding:6px;">';
					(rows || []).forEach((r) => {
						const checked = selected[r.name] ? "checked" : "";
						html +=
							'<label style="display:flex;gap:8px;align-items:center;padding:6px;border-bottom:1px solid #f1f5f9;">' +
							'<input type="checkbox" data-po="' +
							UI().escapeHtml(r.name) +
							'" data-style="' +
							UI().escapeHtml(r.style_no || "") +
							'" data-order-qty="' +
							Number(r.qty || 0) +
							'" ' +
							checked +
							">" +
							'<span style="font-weight:600;">' +
							UI().escapeHtml(r.name) +
							"</span><span>" +
							UI().escapeHtml(r.style_no || "") +
							'</span><span style="color:#64748b;">' +
							UI().escapeHtml(r.customer || "") +
							" · " +
							Number(r.qty || 0) +
							"</span></label>";
					});
					html += "</div>";
					dlg.fields_dict.picker_html.$wrapper.html(html);
					dlg.fields_dict.picker_html.$wrapper.off("change.accShared").on("change.accShared", "input[data-po]", function () {
						const po = $(this).attr("data-po");
						if (this.checked) {
							selected[po] = {
								style_no: $(this).attr("data-style") || "",
								order_qty: Number($(this).attr("data-order-qty") || 0),
							};
						} else {
							delete selected[po];
						}
						paintAlloc();
					});
				});
		}

		dlg.fields_dict.search.$input.on("input", frappe.utils.debounce(paint, 350));
		dlg.fields_dict.received_qty.$input.on("input change", paintAlloc);
		dlg.onhide = () => setTimeout(() => dlg.$wrapper && dlg.$wrapper.remove(), 250);
		dlg.show();
		paint();
		paintAlloc();
	}

	function renderReceiptPanel(frm) {
		const $wrap = frm.fields_dict.receipt_panel_html && frm.fields_dict.receipt_panel_html.$wrapper;
		if (!$wrap) return;
		UI().injectCommonStyles();

		if (!frm.doc.production_order) {
			$wrap.html('<div class="acc-card"><div style="color:#64748b;">请先在上方选择【生产单 / 款号】，系统将自动加载可选辅料类型。</div></div>');
			return;
		}

		const po = frm.doc.production_order;
		const cached = frm.__acc_po_cache && frm.__acc_po_cache.po_name === po ? frm.__acc_po_cache.data : null;
		if (!cached) {
			$wrap.html('<div class="acc-card">正在加载辅料类型...</div>');
			frappe
				.xcall(
					"accessories_management.accessories_management.doctype.accessory_receipt.accessory_receipt.get_production_order_info",
					{ production_order: po, receipt_name: frm.is_new && frm.is_new() ? "" : frm.doc.name || "" }
				)
				.then((data) => {
					frm.__acc_po_cache = { po_name: po, data };
					renderReceiptPanel(frm);
				});
			return;
		}

		const types = cached.accessory_types || [];
		const typeByName = {};
		types.forEach((t) => {
			typeByName[t.type_name] = t;
		});
		const isConfirmed = frm.doc.receipt_status === "已确认";
		const rows = frm.doc.items || [];
		const selectedMap = {};
		rows.forEach((r) => {
			if (r.accessory_type) selectedMap[r.accessory_type] = r;
		});
		// 多款共用 accessories already received for this style on another style's receipt.
		const sharedRecs = cached.shared_records || [];
		const sharedByType = {};
		sharedRecs.forEach((rec) => {
			if (!rec.accessory_type) return;
			if (!sharedByType[rec.accessory_type]) sharedByType[rec.accessory_type] = [];
			sharedByType[rec.accessory_type].push(rec);
		});

		const byCat = {};
		types.forEach((t) => {
			const c = t.category || "其他";
			if (!byCat[c]) byCat[c] = [];
			byCat[c].push(t);
		});
		if (!byCat[CUSTOM_TYPE_CATEGORY]) byCat[CUSTOM_TYPE_CATEGORY] = [];

		let html = '<div class="acc-panel"><div class="acc-card">';
		html += '<div class="acc-card-head"><div class="acc-card-title">1. 勾选本款所需辅料类型（支持先建未到货项实收填 0）</div>';
		html += UI().statusPill(frm.doc.receipt_status || "草稿") + "</div>";

		Object.keys(byCat).forEach((cat) => {
			html += '<div style="margin-bottom:8px;"><div style="font-size:12px;font-weight:700;color:#475569;margin-bottom:4px;">' + UI().escapeHtml(cat) + "</div>";
			html += '<div style="display:flex;flex-wrap:wrap;gap:6px;">';
			byCat[cat].forEach((t) => {
				const active = Boolean(selectedMap[t.type_name]);
				if (!active && sharedByType[t.type_name]) {
					html +=
						'<button type="button" class="btn btn-sm btn-default" disabled data-shared-locked="' +
						UI().escapeHtml(t.type_name) +
						'" title="已由共用款录入" style="opacity:1;background:#f3e8ff;border-color:#d8b4fe;color:#7e22ce;cursor:not-allowed;">🔗 ' +
						UI().escapeHtml(t.type_name) +
						"（共用）</button>";
					return;
				}
				html +=
					'<button type="button" class="btn btn-sm ' +
					(active ? "btn-primary" : "btn-default") +
					'" data-toggle-type="' +
					UI().escapeHtml(t.type_name) +
					'" ' +
					(isConfirmed ? "disabled" : "") +
					">" +
					(active ? "✓ " : "+ ") +
					UI().escapeHtml(t.type_name) +
					"</button>";
			});
			if (cat === CUSTOM_TYPE_CATEGORY) {
				html +=
					'<button type="button" class="btn btn-sm btn-default" data-custom-type="1" style="border-style:dashed;" ' +
					(isConfirmed ? "disabled" : "") +
					">+ 其它（自定义名称）</button>";
			}
			html += "</div></div>";
		});
		html += "</div>";

		html += '<div class="acc-card"><div class="acc-card-head"><div class="acc-card-title">2. 填写单据数量与实收数量（自动计算差额）</div></div>';
		const lockedTypes = Object.keys(sharedByType).filter((name) => !selectedMap[name]);
		if (lockedTypes.length) {
			html +=
				'<div data-shared-block="1" style="border:1px solid #e9d5ff;background:#faf5ff;border-radius:10px;padding:10px;margin-bottom:8px;">' +
				'<div style="font-weight:700;color:#7e22ce;margin-bottom:6px;">共用辅料（已在共用款录入，自动带出，无需再填）</div>';
			lockedTypes.forEach((name) => {
				sharedByType[name].forEach((rec) => {
					const v = computeVariance(rec.doc_qty, rec.received_qty);
					html +=
						'<div style="display:flex;flex-wrap:wrap;gap:4px 12px;align-items:baseline;padding:6px 0;border-top:1px dashed #e9d5ff;">' +
						'<span style="font-weight:700;min-width:72px;">🔗 ' +
						UI().escapeHtml(name) +
						"</span>" +
						"<span>单据 " +
						Number(rec.doc_qty || 0) +
						"</span><span>实收 <b>" +
						Number(rec.received_qty || 0) +
						"</b> " +
						UI().escapeHtml(rec.uom || "PCS") +
						'</span><span style="color:' +
						v.color +
						';font-weight:700;">' +
						UI().escapeHtml(v.label) +
						"</span>" +
						'<span style="font-size:12px;color:#7e22ce;flex-basis:100%;">与 ' +
						UI().escapeHtml(rec.shared_styles || "") +
						" 共用，总数 " +
						Number(rec.shared_total_qty || 0) +
						(rec.source_receipt ? " · 来自接收单 " + UI().escapeHtml(rec.source_receipt) : "") +
						(rec.spec_note ? " · " + UI().escapeHtml(rec.spec_note) : "") +
						"</span></div>";
				});
			});
			html += "</div>";
		}
		if (!rows.length) {
			html +=
				'<div style="color:#64748b;">' +
				(lockedTypes.length ? "请点击上方辅料类型按钮，只添加本款独有的辅料。" : "请点击上方辅料类型按钮添加接收明细。") +
				"</div>";
		} else {
			html += '<div style="display:flex;flex-direction:column;gap:8px;">';
			rows.forEach((r, idx) => {
				const docQty = Number(r.doc_qty || 0);
				const recQty = Number(r.received_qty || 0);
				const v = computeVariance(docQty, recQty);
				const useBreakdown = Number(r.use_category_breakdown || 0) === 1;
				const recLocked = isConfirmed || useBreakdown || r.size_split === "分码" || Number(r.shared_receipt || 0) === 1;
				const catRows = useBreakdown ? parseCategoryRows(r.category_breakdown_json) : [];
				const catTotal = catRows.reduce((sum, item) => sum + Math.max(0, parseInt(item.qty || 0, 10) || 0), 0);

				html += '<div data-item-card="' + idx + '" style="border:1px solid #e2e8f0;border-radius:10px;padding:10px;background:#f8fafc;">';
				html += '<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:8px;">';
				html += '<div style="font-weight:700;font-size:14.5px;">' + (idx + 1) + ". " + UI().escapeHtml(r.accessory_type) + " (" + UI().escapeHtml(r.uom || "PCS") + ")</div>";
				html += '<div style="display:flex;align-items:center;gap:6px;">';
				html += '<span data-variance-badge="' + idx + '" style="font-weight:800;color:' + v.color + ';">' + UI().escapeHtml(v.label) + "</span>";
				if (!isConfirmed) {
					html += '<button type="button" class="btn btn-xs btn-default" data-remove-idx="' + idx + '">移除</button>';
				}
				html += "</div></div>";
				html += '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:8px;">';
				html +=
					'<div><label style="font-size:12px;color:#475569;">单据数量</label>' +
					'<input type="number" min="0" class="form-control input-sm" data-row-idx="' +
					idx +
					'" data-field="doc_qty" value="' +
					docQty +
					'" ' +
					(isConfirmed ? "readonly" : "") +
					"></div>";
				html +=
					'<div><label style="font-size:12px;color:#475569;">实收数量' +
					(useBreakdown ? "（按明细汇总）" : "") +
					"</label>" +
					'<input type="number" min="0" class="form-control input-sm" data-row-idx="' +
					idx +
					'" data-field="received_qty" value="' +
					recQty +
					'" ' +
					(recLocked ? "readonly " : "") +
					'style="' +
					(recLocked ? "background:#e2e8f0;color:#0f172a;font-weight:700;cursor:not-allowed;" : "") +
					'">' +
					'<label style="display:inline-flex;align-items:center;gap:6px;margin-top:6px;margin-bottom:0;font-size:12.5px;font-weight:600;color:#1e293b;cursor:pointer;user-select:none;">' +
					'<input type="checkbox" data-cat-toggle-idx="' +
					idx +
					'" ' +
					(useBreakdown ? "checked " : "") +
					(isConfirmed ? "disabled" : "") +
					'><span>分类明细</span></label></div>';
				html +=
					'<div><label style="font-size:12px;color:#475569;">规格/颜色备注</label>' +
					'<input type="text" class="form-control input-sm" data-row-idx="' +
					idx +
					'" data-field="spec_note" value="' +
					UI().escapeHtml(r.spec_note || "") +
					'" ' +
					(isConfirmed ? "readonly" : "") +
					"></div>";
				html += "</div>";
				if (useBreakdown) {
					html += '<div style="margin-top:10px;border:1px solid #cbd5e1;border-radius:8px;background:#ffffff;padding:8px;">';
					html += '<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:6px;">';
					html +=
						'<span data-cat-summary="' +
						idx +
						'" style="font-size:12px;font-weight:700;color:#0e7490;">分类明细（' +
						catRows.length +
						" 行 · 合计 " +
						catTotal +
						" " +
						UI().escapeHtml(r.uom || "PCS") +
						")</span>";
					if (!isConfirmed) {
						html += '<div style="display:flex;gap:6px;align-items:center;">';
						html += '<button type="button" class="btn btn-xs btn-primary" data-cat-add-idx="' + idx + '">+ 添加行</button>';
						html += '<button type="button" class="btn btn-xs btn-danger" data-cat-del-idx="' + idx + '">删除所选</button>';
						html += "</div>";
					}
					html += "</div>";
					html += '<table style="width:100%;table-layout:fixed;border-collapse:collapse;font-size:12.5px;">';
					html += '<colgroup><col style="width:32px;"><col style="width:30%;"><col><col style="width:84px;"></colgroup>';
					html +=
						'<thead><tr style="background:#f1f5f9;color:#334155;">' +
						'<th style="text-align:center;padding:6px 4px;border:1px solid #e2e8f0;">' +
						'<input type="checkbox" data-cat-check-all-idx="' +
						idx +
						'" ' +
						(isConfirmed ? "disabled" : "") +
						">" +
						"</th>" +
						'<th style="padding:6px 8px;border:1px solid #e2e8f0;">PO</th>' +
						'<th style="padding:6px 8px;border:1px solid #e2e8f0;">类型</th>' +
						'<th style="padding:6px 8px;border:1px solid #e2e8f0;">数量</th>' +
						"</tr></thead><tbody>";
					if (!catRows.length) {
						html +=
							'<tr><td colspan="4" style="text-align:center;color:#94a3b8;padding:10px;border:1px solid #e2e8f0;">暂无明细行，请点击「+ 添加行」</td></tr>';
					} else {
						catRows.forEach((cr, rIdx) => {
							html +=
								"<tr>" +
								'<td style="text-align:center;padding:4px;border:1px solid #e2e8f0;vertical-align:middle;">' +
								'<input type="checkbox" data-cat-check-idx="' +
								idx +
								'" data-cat-row="' +
								rIdx +
								'" ' +
								(isConfirmed ? "disabled" : "") +
								">" +
								"</td>" +
								'<td style="padding:4px;border:1px solid #e2e8f0;">' +
								'<input type="text" class="form-control input-sm" placeholder="输入PO" data-cat-input-idx="' +
								idx +
								'" data-cat-row="' +
								rIdx +
								'" data-cat-field="po" value="' +
								UI().escapeHtml(cr.po || "") +
								'" ' +
								(isConfirmed ? "readonly" : "") +
								">" +
								"</td>" +
								'<td style="padding:4px;border:1px solid #e2e8f0;">' +
								'<input type="text" class="form-control input-sm" placeholder="输入类别" data-cat-input-idx="' +
								idx +
								'" data-cat-row="' +
								rIdx +
								'" data-cat-field="label" value="' +
								UI().escapeHtml(cr.label || "") +
								'" ' +
								(isConfirmed ? "readonly" : "") +
								">" +
								"</td>" +
								'<td style="padding:4px;border:1px solid #e2e8f0;">' +
								'<input type="number" min="0" class="form-control input-sm" placeholder="0" data-cat-input-idx="' +
								idx +
								'" data-cat-row="' +
								rIdx +
								'" data-cat-field="qty" value="' +
								Number(cr.qty || 0) +
								'" ' +
								(isConfirmed ? "readonly" : "") +
								">" +
								"</td>" +
								"</tr>";
						});
					}
					html += "</tbody></table></div>";
				}
				const meta = typeByName[r.accessory_type] || {};
					const policy = resolveSizeSplitPolicy(r.accessory_type, meta);
					const canSplit = policy !== "不分码";
					const isShared = Number(meta.is_shared || 0) === 1 || /吊牌|绳|主标|主唛|产地唛|尺码标|尺码唛|特殊唛|纽扣/.test(String(r.accessory_type || ""));
					if (canSplit || isShared) {
						html += '<div style="margin-top:8px;display:flex;gap:8px;align-items:center;flex-wrap:wrap;">';
						if (canSplit) {
							html +=
								'<button type="button" class="btn btn-xs ' +
								(r.size_split === "分码" ? "btn-primary" : "btn-default") +
								'" data-size-idx="' +
								idx +
								'" ' +
								(isConfirmed ? "disabled" : "") +
								">" +
								(r.size_split === "分码" ? "编辑分码" : "分码填数量") +
								"</button>";
							const sizeRows = parseRows(r.size_qtys_json);
							if (r.size_split === "分码" && sizeRows.length) {
								const summary = sizeRows.map((x) => x.size + " " + Number(x.qty || 0)).join(" / ");
								html +=
									'<span style="font-size:12px;color:#1d4ed8;">' +
									UI().escapeHtml(summary) +
									"（合计 " +
									Number(r.size_total_qty || 0) +
									"）</span>";
							}
						}
						if (isShared) {
							html +=
								'<button type="button" class="btn btn-xs ' +
								(r.shared_receipt ? "btn-primary" : "btn-default") +
								'" data-shared-idx="' +
								idx +
								'" ' +
								(isConfirmed ? "disabled" : "") +
								">" +
								(r.shared_receipt ? "编辑共用" : "多款共用") +
								"</button>";
							if (r.shared_receipt) {
								const sharedPicks = parseRows(r.shared_styles_json);
								const sharedTotal = Number(r.shared_total_qty || 0);
								if (sharedPicks.reduce((sum, s) => sum + (Number(s.qty) || 0), 0) !== sharedTotal) {
									const shares = allocateByOrderQty(
										sharedTotal,
										sharedPicks.map((s) => s.order_qty)
									);
									sharedPicks.forEach((s, i) => {
										s.qty = shares[i];
									});
								}
								const sharedShort = sharedShortage(sharedPicks).short;
								const names = sharedPicks
									.map((s) => (s.style_no || s.production_order) + (s.qty ? " " + Number(s.qty) : ""))
									.join("、");
								html +=
									'<span style="font-size:12px;color:#7e22ce;">共用：' +
									UI().escapeHtml(names) +
									"，实收 " +
									Number(r.shared_total_qty || 0) +
									(sharedShort > 0 ? '，<b style="color:#dc2626;">不够分，少 ' + sharedShort + "</b>" : "") +
									"</span>";
							}
						}
						html += "</div>";
					}
				if (r.accessory_record) {
					html +=
						'<div style="margin-top:6px;font-size:12px;"><a href="/desk/accessory-record/' +
						encodeURIComponent(r.accessory_record) +
						'">查看辅料记录：' +
						UI().escapeHtml(r.accessory_record) +
						"</a></div>";
				}
				html += "</div>";
			});
			html += "</div>";
		}

		html += '<div class="acc-actions">';
		if (!isConfirmed) {
			html += '<button type="button" class="btn btn-default" id="acc-rec-save">保存草稿</button>';
			html += '<button type="button" class="btn btn-success" id="acc-rec-confirm">确认接收并生成辅料记录</button>';
		} else {
			html += '<button type="button" class="btn btn-primary" id="acc-rec-open-card">制作 / 查看辅料卡</button>';
			html += '<button type="button" class="btn btn-default" id="acc-rec-open-records">查看本款辅料记录</button>';
		}
		html += "</div></div></div>";

		$wrap.html(html);

		$wrap.find("[data-toggle-type]").on("click", function () {
			const typeName = $(this).attr("data-toggle-type");
			const existingIdx = (frm.doc.items || []).findIndex((r) => r.accessory_type === typeName);
			if (existingIdx >= 0) {
				frm.get_field("items").grid.grid_rows[existingIdx].remove();
			} else {
				const meta = types.find((t) => t.type_name === typeName) || {};
				const row = frm.add_child("items", {
					accessory_type: typeName,
					uom: meta.default_uom || "PCS",
					doc_qty: frm.doc.order_qty || 0,
					received_qty: frm.doc.order_qty || 0,
					size_split: meta.size_split_policy === "必须分码" ? "分码" : "不分码",
				});
				if (!row.doc_qty) row.doc_qty = 0;
			}
			frm.refresh_field("items");
			renderReceiptPanel(frm);
		});

		$wrap.find("[data-custom-type]").on("click", function () {
			frappe.prompt(
				[{ fieldtype: "Data", fieldname: "type_name", label: __("辅料名称"), reqd: 1 }],
				(values) => {
					const typeName = String(values.type_name || "").trim();
					if (!typeName) return;
					frappe
						.xcall(
							"accessories_management.accessories_management.doctype.accessory_receipt.accessory_receipt.create_custom_accessory_type",
							{ type_name: typeName }
						)
						.then((meta) => {
							if (!meta || !meta.type_name) return;
							if (!types.some((t) => t.type_name === meta.type_name)) types.push(meta);
							if (!(frm.doc.items || []).some((r) => r.accessory_type === meta.type_name)) {
								frm.add_child("items", {
									accessory_type: meta.type_name,
									uom: meta.default_uom || "PCS",
									doc_qty: frm.doc.order_qty || 0,
									received_qty: frm.doc.order_qty || 0,
									size_split: "不分码",
								});
								frm.dirty();
							}
							frm.refresh_field("items");
							renderReceiptPanel(frm);
						});
				},
				__("其它辅料"),
				__("添加")
			);
		});

		$wrap.find("[data-size-idx]").on("click", function () {
			openSizeDialog(frm, Number($(this).attr("data-size-idx")));
		});

		$wrap.find("[data-shared-idx]").on("click", function () {
			openSharedDialog(frm, Number($(this).attr("data-shared-idx")));
		});

		$wrap.find("[data-remove-idx]").on("click", function () {
			const idx = Number($(this).attr("data-remove-idx"));
			if (frm.get_field("items").grid.grid_rows[idx]) {
				frm.get_field("items").grid.grid_rows[idx].remove();
				frm.refresh_field("items");
				renderReceiptPanel(frm);
			}
		});

		$wrap.find("[data-row-idx]").on("change", function () {
			const idx = Number($(this).attr("data-row-idx"));
			const field = $(this).attr("data-field");
			const row = (frm.doc.items || [])[idx];
			if (!row) return;
			if (field === "received_qty" && Number(row.use_category_breakdown || 0) === 1) {
				return;
			}
			let val = $(this).val();
			if (field === "doc_qty" || field === "received_qty") {
				val = Math.max(0, parseInt(val || "0", 10) || 0);
			}
			row[field] = val;
			syncRowVariance(row);
			frm.dirty();
			frm.refresh_field("items");
			renderReceiptPanel(frm);
		});

		$wrap.find("[data-cat-toggle-idx]").on("change", function () {
			const idx = Number($(this).attr("data-cat-toggle-idx"));
			const row = (frm.doc.items || [])[idx];
			if (!row) return;
			const checked = Boolean(this.checked);
			row.use_category_breakdown = checked ? 1 : 0;
			if (checked) {
				clearMutuallyExclusiveModes(row, "breakdown");
				let catRows = parseCategoryRows(row.category_breakdown_json);
				if (!catRows.length) {
					catRows = [{ po: "", label: "", qty: 0 }];
				}
				row.category_breakdown_json = JSON.stringify(catRows);
				const total = catRows.reduce((sum, item) => sum + Math.max(0, parseInt(item.qty || 0, 10) || 0), 0);
				row.received_qty = total;
				row.size_total_qty = total;
				syncRowVariance(row);
			} else {
				row.category_breakdown_json = "";
				const meta = typeByName[row.accessory_type] || {};
				row.size_split = resolveSizeSplitPolicy(row.accessory_type, meta) === "必须分码" ? "分码" : "不分码";
			}
			frm.dirty();
			frm.refresh_field("items");
			renderReceiptPanel(frm);
			if (checked) {
				$wrap.find('[data-cat-input-idx="' + idx + '"][data-cat-row="0"][data-cat-field="po"]').focus();
			}
		});

		$wrap.find("[data-cat-add-idx]").on("click", function () {
			const idx = Number($(this).attr("data-cat-add-idx"));
			const row = (frm.doc.items || [])[idx];
			if (!row) return;
			const catRows = parseCategoryRows(row.category_breakdown_json);
			catRows.push({ po: "", label: "", qty: 0 });
			row.use_category_breakdown = 1;
			row.category_breakdown_json = JSON.stringify(catRows);
			frm.dirty();
			frm.refresh_field("items");
			renderReceiptPanel(frm);
			const newIdx = catRows.length - 1;
			$wrap.find('[data-cat-input-idx="' + idx + '"][data-cat-row="' + newIdx + '"][data-cat-field="po"]').focus();
		});

		$wrap.find("[data-cat-check-all-idx]").on("change", function () {
			const idx = Number($(this).attr("data-cat-check-all-idx"));
			const checked = Boolean(this.checked);
			$wrap.find('[data-cat-check-idx="' + idx + '"]').prop("checked", checked);
		});

		$wrap.find("[data-cat-del-idx]").on("click", function () {
			const idx = Number($(this).attr("data-cat-del-idx"));
			const row = (frm.doc.items || [])[idx];
			if (!row) return;
			const checkedSet = new Set();
			$wrap.find('[data-cat-check-idx="' + idx + '"]:checked').each(function () {
				checkedSet.add(Number($(this).attr("data-cat-row")));
			});
			if (!checkedSet.size) {
				frappe.show_alert({ message: __("请先勾选要删除的分类明细行"), indicator: "orange" });
				return;
			}
			const catRows = parseCategoryRows(row.category_breakdown_json).filter((_, rIdx) => !checkedSet.has(rIdx));
			row.category_breakdown_json = JSON.stringify(catRows);
			const total = catRows.reduce((sum, item) => sum + Math.max(0, parseInt(item.qty || 0, 10) || 0), 0);
			row.received_qty = total;
			row.size_total_qty = total;
			syncRowVariance(row);
			frm.dirty();
			frm.refresh_field("items");
			renderReceiptPanel(frm);
		});

		$wrap.find("[data-cat-input-idx]").on("input", function () {
			const idx = Number($(this).attr("data-cat-input-idx"));
			const rIdx = Number($(this).attr("data-cat-row"));
			const field = $(this).attr("data-cat-field");
			const row = (frm.doc.items || [])[idx];
			if (!row) return;
			const catRows = parseCategoryRows(row.category_breakdown_json);
			if (!catRows[rIdx]) return;
			if (field === "qty") {
				const rawVal = Math.max(0, parseInt($(this).val() || "0", 10) || 0);
				catRows[rIdx].qty = rawVal;
			} else if (field === "po") {
				catRows[rIdx].po = String($(this).val() || "");
			} else if (field === "label") {
				catRows[rIdx].label = String($(this).val() || "");
			}
			row.category_breakdown_json = JSON.stringify(catRows);
			const total = catRows.reduce((sum, item) => sum + Math.max(0, parseInt(item.qty || 0, 10) || 0), 0);
			row.received_qty = total;
			row.size_total_qty = total;
			const v = syncRowVariance(row);
			const $card = $wrap.find('[data-item-card="' + idx + '"]');
			$card.find('[data-field="received_qty"]').val(total);
			$card.find('[data-variance-badge="' + idx + '"]').text(v.label).css("color", v.color);
			$card
				.find('[data-cat-summary="' + idx + '"]')
				.text("分类明细（" + catRows.length + " 行 · 合计 " + total + " " + (row.uom || "PCS") + "）");
			frm.dirty();
		});

		$wrap.find("[data-cat-input-idx]").on("change", function () {
			frm.refresh_field("items");
		});

		$wrap.find("#acc-rec-save").on("click", () => frm.save());
		$wrap.find("#acc-rec-confirm").on("click", function () {
			const $btn = $(this);
			if ($btn.prop("disabled")) return;
			if (!frm.doc.items || !frm.doc.items.length) {
				frappe.msgprint(__("请至少勾选一项辅料"));
				return;
			}
			$btn.prop("disabled", true);
			const ensureSaved = frm.is_new() || frm.is_dirty() ? frm.save() : Promise.resolve();
			Promise.resolve(ensureSaved)
				.then(() =>
					frappe.xcall("accessories_management.accessories_management.doctype.accessory_receipt.accessory_receipt.confirm_receipt", {
						name: frm.doc.name,
					})
				)
				.then((res) => {
					frappe.show_alert({ message: __("已生成 {0} 条辅料记录", [(res.records || []).length]), indicator: "green" });
					frm.reload_doc();
				})
				.catch(() => {
					$btn.prop("disabled", false);
				});
		});

		$wrap.find("#acc-rec-open-card").on("click", () => {
			frappe
				.xcall("accessories_management.accessories_management.doctype.accessory_trim_card.accessory_trim_card.get_or_create_trim_card", {
					production_order: frm.doc.production_order,
				})
				.then((name) => frappe.set_route("Form", "Accessory Trim Card", name));
		});
		$wrap.find("#acc-rec-open-records").on("click", () => {
			frappe.route_options = { production_order: frm.doc.production_order };
			frappe.set_route("List", "Accessory Record");
		});
	}

	frappe.ui.form.on("Accessory Receipt", {
		refresh(frm) {
			renderReceiptPanel(frm);
		},
		production_order(frm) {
			frm.__acc_po_cache = null;
			if (frm.doc.production_order) {
				frappe.db.get_value("Production Order", frm.doc.production_order, ["style_no", "customer", "factory", "qty", "process", "delivery_date"]).then((r) => {
					const d = r && r.message;
					if (d) {
						frm.set_value("style_no", d.style_no || "");
						frm.set_value("customer", d.customer || "");
						frm.set_value("factory", d.factory || "");
						frm.set_value("order_qty", d.qty || 0);
						frm.set_value("route_process", d.process || "");
						frm.set_value("delivery_date", d.delivery_date || "");
					}
					renderReceiptPanel(frm);
				});
			} else {
				renderReceiptPanel(frm);
			}
		},
	});
})();
