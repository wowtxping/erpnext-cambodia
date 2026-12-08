(function () {
	"use strict";

	const UI = () => window.YarnUI;

	function parseComp(frm) {
		try {
			const arr = JSON.parse(frm.doc.composition_json || "[]");
			return Array.isArray(arr) ? arr : [];
		} catch {
			return [];
		}
	}

	function lotVariance(r) {
		const dw = Number(r.doc_weight_kg || 0);
		const rw = Number(r.received_weight_kg || 0);
		// 没填资料（尼龙常见）时不算差额，避免显示成"超重"。
		if (dw <= 0 && Number(r.doc_bags || 0) <= 0) return { color: "#64748b", text: "无资料，不比对" };
		const wv = rw - dw;
		const bv = Number(r.received_bags || 0) - Number(r.doc_bags || 0);
		const color = rw <= 0 ? "#64748b" : wv < -0.01 ? "#dc2626" : wv > 0.01 ? "#15803d" : "#0f172a";
		return { color, text: (bv >= 0 ? "+" : "") + bv + " 包 / " + (wv >= 0 ? "+" : "") + wv.toFixed(2) + " KG" };
	}

	function injectLotStyles() {
		if (document.getElementById("yarn-receipt-lot-css")) return;
		const css = [
			".yarn-lot-list { display: flex; flex-direction: column; gap: 8px; margin-bottom: 10px; }",
			".yarn-lot-row { border: 1px solid #e2e8f0; border-radius: 10px; padding: 10px 12px; background: #f8fafc; }",
			".yarn-lot-row.is-editable { cursor: pointer; }",
			".yarn-lot-row.is-editable:hover { border-color: #93c5fd; background: #f1f5ff; }",
			".yarn-lot-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 6px; }",
			".yarn-lot-name { font-weight: 700; color: #0f172a; min-width: 0; overflow-wrap: anywhere; }",
			".yarn-lot-sub { font-weight: 500; color: #475569; }",
			".yarn-lot-btns { display: flex; gap: 6px; flex-shrink: 0; }",
			".yarn-lot-btns .btn { min-width: 40px; }",
			".yarn-lot-nums { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px; font-size: 13px; }",
			".yarn-lot-nums > div { display: flex; flex-direction: column; }",
			".yarn-lot-nums span { font-size: 11.5px; color: #64748b; }",
			".yarn-lot-remark { margin-top: 4px; font-size: 12px; color: #475569; }",
			".yarn-lot-add-btn { width: 100%; }",
			".yarn-card-nylon .yarn-card-title { color: #6d28d9; }",
			".yarn-lot-row.is-nylon { background: #faf5ff; border-color: #e9d5ff; }",
			".yarn-lot-row.is-nylon.is-editable:hover { border-color: #c4b5fd; background: #f5f0ff; }",
			".yarn-card-nylon .yarn-lot-add-btn { background: #7c3aed; border-color: #7c3aed; }",
			"@media (min-width: 768px) { .yarn-lot-add-btn { width: auto; } }",
			"@media (max-width: 480px) { .yarn-lot-nums { grid-template-columns: 1fr 1fr; } .yarn-lot-nums > div:last-child { grid-column: 1 / -1; } }",
			// 手机上弹窗也保持两列（资料包数 | 资料重量、实收包数 | 实收重量），少滚动。
			".yarn-lot-dialog .form-section .section-body { display: flex; flex-wrap: nowrap; gap: 12px; }",
			".yarn-lot-dialog .form-section .section-body > .form-column { flex: 1 1 0; min-width: 0; padding-left: 0; padding-right: 0; }",
			".yarn-lot-dialog .form-section .section-head { margin-bottom: 4px; }",
			".yarn-lot-dialog .modal-body .form-section { padding-top: 6px; padding-bottom: 0; }",
			".yarn-lot-dialog .modal-body .frappe-control { margin-bottom: 10px; }",
			".yarn-lot-dialog-diff { font-size: 13px; padding: 8px 10px; border-radius: 8px; background: #f1f5f9; }",
		].join("\n");
		const el = document.createElement("style");
		el.id = "yarn-receipt-lot-css";
		el.textContent = css;
		document.head.appendChild(el);
	}

	// 尼龙行（3. 添加尼龙）和普通缸号行在同一张明细表里，用 is_nylon 区分。
	const NYLON_COMP_JSON = '[{"fiber": "锦纶", "percentage": 100}]';
	const NYLON_COMP_SUMMARY = "100% 锦纶";
	const isNylon = (r) => !!Number((r && r.is_nylon) || 0);

	// 缸号行改成弹窗录入：idx = null 新增，否则编辑第 idx 行。nylon = true 时录尼龙。
	function openLotDialog(frm, idx, preset, nylon) {
		const editing = idx !== null && idx !== undefined;
		const row = editing ? (frm.doc.items || [])[idx] : null;
		if (editing && !row) return;
		if (editing) nylon = isNylon(row);
		const init = row || preset || {};
		const what = nylon ? "尼龙" : "缸号";
		const seq = editing ? (frm.doc.items || []).filter((r, i) => i <= idx && isNylon(r) === !!nylon).length : 0;
		const dlg = new frappe.ui.Dialog({
			title: editing ? __("修改{0} #{1}", [what, seq]) : __("添加{0}", [what]),
			fields: [
				{ fieldname: "color_name", fieldtype: "Data", label: "颜色", reqd: 1, default: init.color_name || "" },
				{ fieldtype: "Section Break" },
				{ fieldname: "dye_lot", fieldtype: "Data", label: nylon ? "缸号 / 批号" : "缸号", reqd: nylon ? 0 : 1, default: init.dye_lot || "" },
				{ fieldtype: "Column Break" },
				{ fieldname: "color_code", fieldtype: "Data", label: "色号", default: init.color_code || "" },
				...(nylon
					? [
							{ fieldtype: "Section Break" },
							{ fieldname: "yarn_count", fieldtype: "Data", label: "规格（如 70D/2）", default: init.yarn_count || "" },
							{ fieldtype: "Column Break" },
							{ fieldname: "nylon_comp_html", fieldtype: "HTML", options: '<div style="padding-top:26px;color:#475569;font-size:13px;">成分：100% 锦纶（尼龙）</div>' },
					  ]
					: []),
				{ fieldtype: "Section Break", label: "资料（送货单）" },
				{ fieldname: "doc_bags", fieldtype: "Int", label: "资料包数", default: init.doc_bags || 0 },
				{ fieldtype: "Column Break" },
				{ fieldname: "doc_weight_kg", fieldtype: "Float", label: "资料重量(KG)", precision: 2, default: init.doc_weight_kg || 0 },
				{ fieldtype: "Section Break", label: "实收" },
				{ fieldname: "received_bags", fieldtype: "Int", label: "实收包数", reqd: nylon ? 1 : 0, default: init.received_bags || 0 },
				{ fieldtype: "Column Break" },
				{ fieldname: "received_weight_kg", fieldtype: "Float", label: "实收重量(KG)", precision: 2, reqd: nylon ? 1 : 0, default: init.received_weight_kg || 0 },
				{ fieldtype: "Section Break" },
				{ fieldname: "diff_html", fieldtype: "HTML" },
				{ fieldname: "remarks", fieldtype: "Data", label: "备注", default: init.remarks || "" },
			],
			primary_action_label: editing ? __("保存") : __("完成"),
			primary_action(values) {
				if (save(values)) dlg.hide();
			},
		});
		dlg.$wrapper.addClass("yarn-lot-dialog");
		if (!editing) {
			// 同一颜色常有好几个缸号：保存后弹窗保留颜色 / 色号，清空缸号和数量继续录。
			dlg.set_secondary_action_label(nylon ? __("保存，再加一个尼龙") : __("保存，再加一个缸号"));
			dlg.set_secondary_action(() => {
				const values = dlg.get_values();
				if (!values || !save(values)) return;
				dlg.hide();
				openLotDialog(frm, null, { color_name: values.color_name, color_code: values.color_code, yarn_count: values.yarn_count }, nylon);
			});
		}

		function clean(values) {
			return {
				color_name: (values.color_name || "").trim(),
				color_code: (values.color_code || "").trim(),
				dye_lot: (values.dye_lot || "").trim(),
				doc_bags: Math.max(0, parseInt(values.doc_bags || 0, 10) || 0),
				doc_weight_kg: Math.max(0, Math.round((parseFloat(values.doc_weight_kg || 0) || 0) * 100) / 100),
				received_bags: Math.max(0, parseInt(values.received_bags || 0, 10) || 0),
				received_weight_kg: Math.max(0, Math.round((parseFloat(values.received_weight_kg || 0) || 0) * 100) / 100),
				remarks: (values.remarks || "").trim(),
				...(nylon ? { yarn_count: (values.yarn_count || "").trim() } : {}),
			};
		}

		function save(values) {
			const v = clean(values);
			if (nylon) {
				// 尼龙：只有颜色、实收包数、实收重量必填。
				if (!v.color_name || v.received_bags <= 0 || v.received_weight_kg <= 0) {
					frappe.msgprint(__("尼龙必须填写颜色、实收包数和实收重量"));
					return false;
				}
			} else if (!v.color_name || !v.dye_lot) {
				frappe.msgprint(__("颜色和缸号必须填写"));
				return false;
			}
			const same = (frm.doc.items || []).filter((r) => isNylon(r) === !!nylon);
			const dupRow = v.dye_lot && same.find(
				(r) => r !== row && (r.color_name || "").trim().toLowerCase() === v.color_name.toLowerCase() && (r.dye_lot || "").trim().toLowerCase() === v.dye_lot.toLowerCase()
			);
			if (dupRow) {
				frappe.msgprint(__("{0}第 {1} 行已经是 {2} · {3}，请直接修改那一行", [nylon ? "尼龙" : "缸号", same.indexOf(dupRow) + 1, v.color_name, v.dye_lot]));
				return false;
			}
			const common = nylon
				? { is_nylon: 1, composition_summary: NYLON_COMP_SUMMARY, composition_json: NYLON_COMP_JSON }
				: {
						is_nylon: 0,
						yarn_count: frm.doc.yarn_count || "",
						composition_summary: frm.doc.composition_summary || "",
						composition_json: frm.doc.composition_json || "",
				  };
			if (editing) {
				Object.assign(row, v);
				Object.keys(common).forEach((k) => {
					row[k] = common[k] || row[k];
				});
			} else {
				frm.add_child("items", Object.assign({}, common, v));
			}
			frm.dirty();
			frm.refresh_field("items");
			renderReceiptPanel(frm);
			return true;
		}

		function updateDiff() {
			// 直接读输入框的原始值：在 input 事件里调 dlg.get_values() 会把必填的数字框清空。
			const raw = {};
			["doc_bags", "doc_weight_kg", "received_bags", "received_weight_kg"].forEach((f) => {
				raw[f] = String(dlg.fields_dict[f].$input.val() || "").replace(/,/g, "");
			});
			const v = clean(raw);
			const d = lotVariance(v);
			dlg.fields_dict.diff_html.$wrapper.html('<div class="yarn-lot-dialog-diff">差额（实收 − 资料）：<b style="color:' + d.color + ';">' + d.text + "</b></div>");
		}
		["doc_bags", "doc_weight_kg", "received_bags", "received_weight_kg"].forEach((f) => {
			dlg.fields_dict[f].$input.on("input change", updateDiff);
			dlg.fields_dict[f].$input.attr("inputmode", f.endsWith("_kg") ? "decimal" : "numeric");
		});
		updateDiff();
		// 颜色已带出时光标直接放到缸号（弹窗打开后 Frappe 会先聚焦第一个框，所以等它之后再设）。
		const first = init.color_name ? "dye_lot" : "color_name";
		if (nylon) dlg.$wrapper.addClass("yarn-lot-dialog-nylon");
		dlg.$wrapper.one("shown.bs.modal", () => setTimeout(() => dlg.fields_dict[first].$input.trigger("focus"), 50));
		dlg.show();
	}

	function renderReceiptPanel(frm) {
		const $wrap = frm.fields_dict.receipt_panel_html && frm.fields_dict.receipt_panel_html.$wrapper;
		if (!$wrap) return;
		UI().injectCommonStyles();
		injectLotStyles();

		const shared = !!frm.doc.is_shared;
		if (shared ? !(frm.doc.shared_styles || "").trim() : !frm.doc.production_order) {
			const hint = shared ? "请先在上方输入【生产单 / 款号（多款共用）】" : "请先在上方选择【生产单 / 款号】";
			$wrap.html('<div class="yarn-card"><div style="color:#64748b;">' + hint + "，系统将加载纱线成分与标准配置。</div></div>");
			return;
		}

		// 多款共用没有生产单：只加载成分标准（缓存键用空字符串）。
		const po = shared ? "" : frm.doc.production_order;
		const cached = frm.__yarn_po_cache && frm.__yarn_po_cache.po === po ? frm.__yarn_po_cache.data : null;
		if (!cached) {
			$wrap.html('<div class="yarn-card">正在加载成分标准...</div>');
			frappe
				.xcall("yarn_management.yarn_management.doctype.yarn_receipt.yarn_receipt.get_production_order_info", {
					production_order: po,
				})
				.then((data) => {
					frm.__yarn_po_cache = { po, data };
					renderReceiptPanel(frm);
				});
			return;
		}

		const standards = cached.fiber_standards || [];
		const isConfirmed = frm.doc.receipt_status === "已确认";
		let blend = parseComp(frm);
		if (!blend.length && standards.length) {
			blend = [{ fiber: standards[0].fiber_name, percentage: 100 }];
			frm.doc.composition_json = JSON.stringify(blend);
			frm.doc.composition_summary = "100% " + standards[0].fiber_name;
		}

		const totalPct = blend.reduce((s, x) => s + (Number(x.percentage) || 0), 0);
		let weightedRegain = 0;
		blend.forEach((b) => {
			const st = standards.find((s) => s.fiber_name === b.fiber);
			if (st) weightedRegain += Number(st.official_regain_pct || 0) * (Number(b.percentage || 0) / 100);
		});
		const weightedMoist = weightedRegain > 0 ? (weightedRegain / (100 + weightedRegain)) * 100 : 0;

		let html = '<div class="yarn-panel"><div class="yarn-card">';
		html += '<div class="yarn-card-head"><div class="yarn-card-title">1. 纱线成分配比与支数（混纺自动按比例算公定含水率）</div>';
		html += '<div style="display:flex;gap:6px;align-items:center;"><button type="button" class="btn btn-xs btn-default" id="yarn-edit-std">编辑成分标准</button>' + UI().statusPill(frm.doc.receipt_status || "草稿") + "</div></div>";

		html += '<div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:8px;">';
		blend.forEach((b, idx) => {
			html += '<div style="display:inline-flex;align-items:center;gap:4px;border:1px solid #cbd5e1;border-radius:8px;padding:4px 6px;background:#f8fafc;">';
			html += '<select class="form-control input-xs" style="width:110px;" data-blend-idx="' + idx + '" data-bf="fiber" ' + (isConfirmed ? "disabled" : "") + ">";
			standards.forEach((s) => {
				html += '<option value="' + UI().escapeHtml(s.fiber_name) + '"' + (b.fiber === s.fiber_name ? " selected" : "") + ">" + UI().escapeHtml(s.fiber_name) + "</option>";
			});
			html += "</select>";
			html += '<input type="number" min="1" max="100" step="1" class="form-control input-xs" style="width:65px;" data-blend-idx="' + idx + '" data-bf="percentage" value="' + Number(b.percentage || 0) + '" ' + (isConfirmed ? "readonly" : "") + "><span>%</span>";
			if (!isConfirmed && blend.length > 1) {
				html += '<button type="button" class="btn btn-xs btn-default" data-blend-del="' + idx + '">×</button>';
			}
			html += "</div>";
		});
		if (!isConfirmed) {
			html += '<button type="button" class="btn btn-xs btn-primary" id="yarn-blend-add">+ 添加混纺成分</button>';
		}
		html += "</div>";
		html += '<div style="font-size:12.5px;color:#334155;margin-bottom:8px;">配比合计：<b style="color:' + (Math.abs(totalPct - 100) <= 0.1 ? "#15803d" : "#dc2626") + ';">' + totalPct.toFixed(1) + '%</b> · 自动计算公定回潮率：<b>' + weightedRegain.toFixed(2) + '%</b> · 折算含水率：<b>' + weightedMoist.toFixed(2) + "%</b></div>";
		html += '<div style="max-width:260px;"><label style="font-size:12px;color:#475569;">支数（如 2/26NM）</label><input type="text" class="form-control input-sm" id="yarn-rec-count" value="' + UI().escapeHtml(frm.doc.yarn_count || "") + '" ' + (isConfirmed ? "readonly" : "") + "></div>";
		html += "</div>";

		const allRows = frm.doc.items || [];
		// 2. 普通缸号行；3. 尼龙行。data-* 用明细表里的真实下标，卡片上的 # 按各自区块编号。
		const lotCard = (r, idx, seq) => {
			const v = lotVariance(r);
			let h = '<div class="yarn-lot-row' + (isNylon(r) ? " is-nylon" : "") + (isConfirmed ? "" : " is-editable") + '" data-lot-edit="' + idx + '">';
			h += '<div class="yarn-lot-top"><div class="yarn-lot-name">#' + seq + " " + UI().escapeHtml(r.color_name || "待填颜色");
			if (r.color_code) h += ' <span class="yarn-lot-sub">' + UI().escapeHtml(r.color_code) + "</span>";
			if (!isNylon(r) || r.dye_lot) h += '<span class="yarn-lot-sub"> · ' + (isNylon(r) ? "批号 " : "缸号 ") + UI().escapeHtml(r.dye_lot || "-") + "</span>";
			if (isNylon(r) && r.yarn_count) h += '<span class="yarn-lot-sub"> · ' + UI().escapeHtml(r.yarn_count) + "</span>";
			h += "</div>";
			if (!isConfirmed) {
				h += '<div class="yarn-lot-btns"><button type="button" class="btn btn-xs btn-default" data-lot-edit-btn="' + idx + '">改</button><button type="button" class="btn btn-xs btn-default" data-lot-del="' + idx + '">删</button></div>';
			}
			h += "</div>";
			h += '<div class="yarn-lot-nums">';
			h += '<div><span>资料</span><b>' + Number(r.doc_bags || 0) + " 包 / " + Number(r.doc_weight_kg || 0).toFixed(2) + " KG</b></div>";
			h += '<div><span>实收</span><b>' + Number(r.received_bags || 0) + " 包 / " + Number(r.received_weight_kg || 0).toFixed(2) + " KG</b></div>";
			h += '<div><span>差额</span><b style="color:' + v.color + ';">' + v.text + "</b></div>";
			h += "</div>";
			if (r.remarks) h += '<div class="yarn-lot-remark">备注：' + UI().escapeHtml(r.remarks) + "</div>";
			if (r.yarn_record) {
				h += '<div style="margin-top:4px;font-size:12px;"><a href="/desk/yarn-record/' + encodeURIComponent(r.yarn_record) + '">查看纱线记录：' + UI().escapeHtml(r.yarn_record) + "</a></div>";
			}
			return h + "</div>";
		};
		const lotSection = (nylon) => {
			const list = allRows.map((r, idx) => ({ r, idx })).filter((x) => isNylon(x.r) === nylon);
			let h = '<div class="yarn-card' + (nylon ? " yarn-card-nylon" : "") + '"><div class="yarn-card-head"><div class="yarn-card-title">';
			h += nylon ? "3. 添加尼龙（成分固定 100% 锦纶，规格按行填写）" : "2. 分缸号收货（资料包数/重量 vs 实收包数/重量）";
			h += "</div></div>";
			if (!list.length) {
				const hint = nylon
					? "没有尼龙就不用填。有的话点下面【+ 添加尼龙】：颜色、实收包数、实收重量必填，其它选填。"
					: "点下面【+ 添加缸号】，在弹窗里填颜色、缸号、资料和实收的包数 / 重量。";
				h += '<div style="color:#64748b;margin-bottom:8px;">' + (isConfirmed ? (nylon ? "没有尼龙。" : "没有缸号明细。") : hint) + "</div>";
			} else {
				h += '<div class="yarn-lot-list">' + list.map((x, i) => lotCard(x.r, x.idx, i + 1)).join("") + "</div>";
			}
			if (!isConfirmed) {
				h += nylon
					? '<button type="button" class="btn btn-primary yarn-lot-add-btn" id="yarn-nylon-add">+ 添加尼龙</button>'
					: '<button type="button" class="btn btn-primary yarn-lot-add-btn" id="yarn-lot-add">+ 添加缸号</button>';
			}
			return h + "</div>";
		};
		html += lotSection(false);
		html += lotSection(true);

		html += '<div class="yarn-actions">';
		if (!isConfirmed) {
			html += '<button type="button" class="btn btn-default" id="yarn-rec-save">保存草稿</button>';
			html += '<button type="button" class="btn btn-success" id="yarn-rec-confirm">确认接收并生成纱线记录</button>';
		} else {
			html += '<button type="button" class="btn btn-primary" id="yarn-rec-records">' + (frm.doc.is_shared ? "查看本单纱线记录" : "查看本款纱线记录") + "</button>";
		}
		html += "</div></div></div>";

		$wrap.html(html);

		function syncBlend(newBlend) {
			const prevJson = frm.doc.composition_json || "";
			const prevSummary = frm.doc.composition_summary || "";
			const newJson = JSON.stringify(newBlend);
			const summary = newBlend.map((x) => x.percentage + "% " + x.fiber).join(" + ");
			let rowsChanged = false;
			(frm.doc.items || []).forEach((row) => {
				if (isNylon(row)) return; // 尼龙行成分固定
				if (
					(!row.composition_json && !row.composition_summary) ||
					row.composition_json === prevJson ||
					row.composition_summary === prevSummary
				) {
					row.composition_json = newJson;
					row.composition_summary = summary;
					rowsChanged = true;
				}
			});
			frm.set_value("composition_json", newJson);
			frm.set_value("composition_summary", summary);
			if (rowsChanged) frm.refresh_field("items");
			renderReceiptPanel(frm);
		}

		$wrap.find("#yarn-edit-std").on("click", () => {
			UI().openFiberStandardsModal(() => {
				frm.__yarn_po_cache = null;
				renderReceiptPanel(frm);
			});
		});
		$wrap.find("[data-blend-idx]").on("change", function () {
			const idx = Number($(this).attr("data-blend-idx"));
			const f = $(this).attr("data-bf");
			blend[idx][f] = f === "percentage" ? parseFloat($(this).val() || "0") || 0 : $(this).val();
			syncBlend(blend);
		});
		$wrap.find("[data-blend-del]").on("click", function () {
			const idx = Number($(this).attr("data-blend-del"));
			blend.splice(idx, 1);
			syncBlend(blend);
		});
		$wrap.find("#yarn-blend-add").on("click", () => {
			const used = new Set(blend.map((b) => b.fiber));
			const next = standards.find((s) => !used.has(s.fiber_name)) || standards[0];
			if (!next) return;
			blend.push({ fiber: next.fiber_name, percentage: 0 });
			syncBlend(blend);
		});
		$wrap.find("#yarn-rec-count").on("change", function () {
			const prevCount = frm.doc.yarn_count || "";
			const nextCount = $(this).val() || "";
			let rowsChanged = false;
			(frm.doc.items || []).forEach((row) => {
				if (isNylon(row)) return; // 尼龙规格按行填写
				if (!row.yarn_count || row.yarn_count === prevCount) {
					row.yarn_count = nextCount;
					rowsChanged = true;
				}
			});
			frm.set_value("yarn_count", nextCount);
			if (rowsChanged) frm.refresh_field("items");
		});
		const openAdd = (nylon) => {
			// 第二行起默认沿用同一区块上一行的颜色 / 色号（尼龙连规格），可以手动改。
			const last = (frm.doc.items || []).filter((r) => isNylon(r) === nylon).slice(-1)[0];
			const preset = last ? { color_name: last.color_name || "", color_code: last.color_code || "", yarn_count: nylon ? last.yarn_count || "" : "" } : null;
			openLotDialog(frm, null, preset, nylon);
		};
		$wrap.find("#yarn-lot-add").on("click", () => openAdd(false));
		$wrap.find("#yarn-nylon-add").on("click", () => openAdd(true));
		$wrap.find("[data-lot-edit-btn]").on("click", function (e) {
			e.stopPropagation();
			openLotDialog(frm, Number($(this).attr("data-lot-edit-btn")));
		});
		$wrap.find(".yarn-lot-row.is-editable").on("click", function (e) {
			if ($(e.target).closest("a,button").length) return;
			openLotDialog(frm, Number($(this).attr("data-lot-edit")));
		});
		$wrap.find("[data-lot-del]").on("click", function (e) {
			e.stopPropagation();
			const idx = Number($(this).attr("data-lot-del"));
			const row = (frm.doc.items || [])[idx];
			if (!row) return;
			frappe.confirm(__("删除{0}（{1} · {2}）？", [isNylon(row) ? "这条尼龙" : "这个缸号", row.color_name || "-", row.dye_lot || "-"]), () => {
				const gr = frm.get_field("items").grid.grid_rows[idx];
				if (gr) gr.remove();
				frm.refresh_field("items");
				renderReceiptPanel(frm);
			});
		});
		$wrap.find("#yarn-rec-save").on("click", () => frm.save());
		$wrap.find("#yarn-rec-confirm").on("click", () => {
			if (!frm.doc.items || !frm.doc.items.length) {
				frappe.msgprint(__("请至少添加一条分缸号明细"));
				return;
			}
			const ensure = frm.is_new() || frm.is_dirty() ? frm.save() : Promise.resolve();
			Promise.resolve(ensure).then(() => {
				frappe
					.xcall("yarn_management.yarn_management.doctype.yarn_receipt.yarn_receipt.confirm_yarn_receipt", { name: frm.doc.name })
					.then((res) => {
						frappe.show_alert({ message: __("已生成 {0} 条纱线记录", [(res.records || []).length]), indicator: "green" });
						frm.reload_doc();
					});
			});
		});
		$wrap.find("#yarn-rec-records").on("click", () => {
			frappe.route_options = frm.doc.is_shared ? { source_receipt: frm.doc.name } : { production_order: frm.doc.production_order };
			frappe.set_route("List", "Yarn Record");
		});
	}

	function injectHeadStyles() {
		if (document.getElementById("yarn-receipt-head-css")) return;
		const css = [
			// 「多款共用」勾选框和左边的生产单输入框对齐（电脑/平板两栏时）。
			"@media (min-width: 768px) {",
			'  [data-doctype="Yarn Receipt"] .frappe-control[data-fieldname="is_shared"] { margin-top: 26px; }',
			"}",
			'[data-doctype="Yarn Receipt"] .frappe-control[data-fieldname="is_shared"] .label-area { font-weight: 600; color: #0f172a; }',
		].join("\n");
		const el = document.createElement("style");
		el.id = "yarn-receipt-head-css";
		el.textContent = css;
		document.head.appendChild(el);
	}

	function lockHead(frm) {
		const confirmed = frm.doc.receipt_status === "已确认";
		["customer", "production_order", "shared_styles", "is_shared"].forEach((f) => frm.set_df_property(f, "read_only", confirmed ? 1 : 0));
	}

	frappe.ui.form.on("Yarn Receipt", {
		setup(frm) {
			// 先选客户，生产单搜索只列该客户的款。
			frm.set_query("production_order", () => (frm.doc.customer ? { filters: { customer: frm.doc.customer } } : {}));
		},
		refresh(frm) {
			injectHeadStyles();
			lockHead(frm);
			renderReceiptPanel(frm);
		},
		customer(frm) {
			if (frm.doc.is_shared || !frm.doc.production_order || !frm.doc.customer) return;
			// 换了客户，原来选的生产单不属于这个客户就清掉。
			frappe.db.get_value("Production Order", frm.doc.production_order, "customer").then((r) => {
				const c = r && r.message && r.message.customer;
				if (c && c !== frm.doc.customer) frm.set_value("production_order", "");
			});
		},
		async is_shared(frm) {
			frm.__yarn_po_cache = null;
			if (frm.doc.is_shared) {
				// 改为手动输入：带上原来选的款号，清掉生产单带出的数量/工序/走货期。
				const prevStyle = frm.doc.style_no || "";
				await frm.set_value("production_order", "");
				await frm.set_value({
					shared_styles: frm.doc.shared_styles || prevStyle,
					order_qty: 0,
					route_process: "",
					delivery_date: "",
				});
				await frm.set_value("style_no", frm.doc.shared_styles || "");
			} else {
				await frm.set_value({ shared_styles: "", style_no: "" });
			}
			renderReceiptPanel(frm);
		},
		shared_styles(frm) {
			if (!frm.doc.is_shared) return;
			frm.set_value("style_no", frm.doc.shared_styles || "");
			renderReceiptPanel(frm);
		},
		production_order(frm) {
			frm.__yarn_po_cache = null;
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
