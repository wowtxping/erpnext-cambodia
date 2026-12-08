(function () {
	"use strict";

	const UI = () => window.YarnUI;

	function renderReturnPanel(frm) {
		const $wrap = frm.fields_dict.return_panel_html && frm.fields_dict.return_panel_html.$wrapper;
		if (!$wrap) return;
		UI().injectCommonStyles();

		const d = frm.doc;
		const status = d.return_status || "草稿";
		const isDraft = status === "草稿";

		let html = '<div class="yarn-panel"><div class="yarn-card">';
		html += '<div class="yarn-card-head"><div class="yarn-card-title">余纱退仓核销 · ' + UI().escapeHtml(d.style_no || d.production_order || "请选择生产单") + "</div>" + UI().statusPill(status) + "</div>";

		html += '<div style="display:flex;flex-wrap:wrap;align-items:center;gap:10px;margin-bottom:10px;">';
		html += '<div><strong>组别：</strong><button type="button" class="btn btn-sm btn-default" id="yarn-ret-group" ' + (isDraft ? "" : "disabled") + ">" + UI().escapeHtml(d.work_group || "A") + " 组 ▾</button></div>";
		if (isDraft && d.production_order) {
			html += '<button type="button" class="btn btn-sm btn-primary" id="yarn-ret-load">加载本款已领纱线</button>';
		}
		html += "</div>";

		const items = d.items || [];
		if (!items.length) {
			html += '<div style="color:#64748b;">请选择生产单后点击【加载本款已领纱线】。无余纱可填 0 KG（但必须走退纱确认以结束流程）。</div>';
		} else {
			html += '<div style="display:flex;flex-direction:column;gap:8px;">';
			items.forEach((r, idx) => {
				html += '<div style="border:1px solid #e2e8f0;border-radius:8px;padding:9px;background:#f8fafc;">';
				html += '<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;">';
				html += '<div><b>' + UI().escapeHtml(r.composition_summary) + " · " + UI().escapeHtml(r.color_name) + " (缸号 " + UI().escapeHtml(r.dye_lot) + ')</b> <span class="yarn-pill gray">累计已领 ' + Number(r.issued_bags || 0) + " 包 / " + Number(r.issued_weight_kg || 0).toFixed(2) + " KG</span></div>";
				html += '<div style="display:flex;gap:6px;align-items:center;"><div><label style="font-size:11px;margin:0;">退回包数</label><input type="number" min="0" class="form-control input-sm" style="width:75px;" data-ret-idx="' + idx + '" data-f="return_bags" value="' + Number(r.return_bags || 0) + '" ' + (isDraft ? "" : "readonly") + '></div><div><label style="font-size:11px;margin:0;">退回重量(KG)</label><input type="number" min="0" step="0.01" class="form-control input-sm" style="width:95px;" data-ret-idx="' + idx + '" data-f="return_weight_kg" value="' + Number(r.return_weight_kg || 0) + '" ' + (isDraft ? "" : "readonly") + "></div>";
				if (isDraft) html += '<button type="button" class="btn btn-xs btn-default" data-zero-idx="' + idx + '">无余纱(0)</button>';
				html += "</div></div>";
				html += '<div style="margin-top:6px;"><input type="text" class="form-control input-sm" placeholder="余纱处理说明（如：全部织完无余纱 / 退回封存）" data-ret-idx="' + idx + '" data-f="return_note" value="' + UI().escapeHtml(r.return_note || "") + '" ' + (isDraft ? "" : "readonly") + "></div>";
				html += "</div>";
			});
			html += "</div>";
		}

		html += '<div class="yarn-actions">';
		if (isDraft) {
			html += '<button type="button" class="btn btn-default" id="yarn-ret-save">保存草稿</button>';
			html += '<button type="button" class="btn btn-success" id="yarn-ret-submit">退纱人签字提交</button>';
		} else if (status === "待仓库签收") {
			html += '<button type="button" class="btn btn-success" id="yarn-ret-confirm">仓库签字确认并结案</button>';
		}
		html += "</div></div></div>";
		$wrap.html(html);

		$wrap.find("#yarn-ret-group").on("click", () => UI().openWorkGroupPicker(frm.doc.work_group, (g) => { frm.set_value("work_group", g); renderReturnPanel(frm); }));
		$wrap.find("#yarn-ret-load").on("click", () => {
			frappe.xcall("yarn_management.yarn_management.doctype.yarn_return.yarn_return.get_returnable_yarn_records", { production_order: frm.doc.production_order }).then((recs) => {
				if (!recs || !recs.length) { frappe.msgprint(__("该生产单暂无已出库且未结案的纱线记录")); return; }
				frm.clear_table("items");
				recs.forEach((r) => {
					frm.add_child("items", {
						yarn_record: r.name,
						composition_summary: r.composition_summary,
						color_name: r.color_name,
						dye_lot: r.dye_lot,
						shelf_location: r.shelf_location,
						issued_bags: r.issued_bags,
						issued_weight_kg: r.issued_weight_kg,
						return_bags: 0,
						return_weight_kg: 0,
					});
				});
				frm.refresh_field("items");
				renderReturnPanel(frm);
			});
		});
		$wrap.find("[data-zero-idx]").on("click", function () {
			const idx = Number($(this).attr("data-zero-idx"));
			const row = (frm.doc.items || [])[idx];
			if (!row) return;
			row.return_bags = 0;
			row.return_weight_kg = 0;
			if (!row.return_note) row.return_note = "生产用完，无余纱";
			frm.dirty();
			frm.refresh_field("items");
			renderReturnPanel(frm);
		});
		$wrap.find("[data-ret-idx]").on("change", function () {
			const idx = Number($(this).attr("data-ret-idx"));
			const f = $(this).attr("data-f");
			const row = (frm.doc.items || [])[idx];
			if (!row) return;
			if (f === "return_bags") row[f] = Math.max(0, parseInt($(this).val() || "0", 10) || 0);
			else if (f === "return_weight_kg") row[f] = Math.max(0, parseFloat($(this).val() || "0") || 0);
			else row[f] = $(this).val();
			frm.dirty();
			frm.refresh_field("items");
		});
		$wrap.find("#yarn-ret-save").on("click", () => frm.save());
		$wrap.find("#yarn-ret-submit").on("click", () => {
			(frm.is_new() || frm.is_dirty() ? frm.save() : Promise.resolve()).then(() =>
				UI()
					.openSignaturePad({ title: __("退纱人签字提交"), askSignerName: true, signerLabel: __("退纱人姓名"), defaultSignerName: frm.doc.returner_name || frappe.session.user_fullname || "", doctype: "Yarn Return", docname: frm.doc.name, filePrefix: "yret_ws" })
					.then((res) => frappe.xcall("yarn_management.yarn_management.doctype.yarn_return.yarn_return.submit_yarn_return", { name: frm.doc.name, signature_url: res.file_url, returner_name: res.signer_name }))
					.then((doc) => { frappe.show_alert({ message: __("退纱单已提交，等待仓库签收"), indicator: "green" }); UI().applyDoc(frm, doc); })
			);
		});
		$wrap.find("#yarn-ret-confirm").on("click", () => {
			UI()
				.openSignaturePad({ title: __("仓库主管签收退纱并结案"), askSignerName: true, defaultSignerName: frappe.session.user_fullname || "", doctype: "Yarn Return", docname: frm.doc.name, filePrefix: "yret_sup" })
				.then((res) => frappe.xcall("yarn_management.yarn_management.doctype.yarn_return.yarn_return.confirm_yarn_return", { name: frm.doc.name, signature_url: res.file_url, signer_name: res.signer_name }))
				.then((doc) => { frappe.show_alert({ message: __("退纱完成，库存与结案状态已更新"), indicator: "green" }); UI().applyDoc(frm, doc); });
		});
	}

	frappe.ui.form.on("Yarn Return", {
		refresh(frm) { renderReturnPanel(frm); },
		production_order(frm) {
			if (frm.doc.production_order) {
				frappe.db.get_value("Production Order", frm.doc.production_order, ["style_no", "customer", "factory", "qty"]).then((r) => {
					const d = r && r.message;
					if (d) { frm.set_value("style_no", d.style_no || ""); frm.set_value("customer", d.customer || ""); frm.set_value("factory", d.factory || ""); frm.set_value("order_qty", d.qty || 0); }
					renderReturnPanel(frm);
				});
			}
		},
	});
})();
