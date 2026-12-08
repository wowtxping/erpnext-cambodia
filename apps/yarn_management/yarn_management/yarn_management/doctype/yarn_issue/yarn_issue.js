(function () {
	"use strict";

	const UI = () => window.YarnUI;

	function renderIssuePanel(frm) {
		const $wrap = frm.fields_dict.issue_panel_html && frm.fields_dict.issue_panel_html.$wrapper;
		if (!$wrap) return;
		UI().injectCommonStyles();

		const d = frm.doc;
		const status = d.issue_status || "草稿";
		const isDraft = status === "草稿";

		let html = '<div class="yarn-panel"><div class="yarn-card">';
		html += '<div class="yarn-card-head"><div class="yarn-card-title">纱线领料出库 · ' + UI().escapeHtml(d.style_no || d.production_order || "请选择生产单") + "</div>" + UI().statusPill(status) + "</div>";

		html += '<div style="display:flex;flex-wrap:wrap;align-items:center;gap:10px;margin-bottom:10px;">';
		html += '<div><strong>组别：</strong><button type="button" class="btn btn-sm btn-default" id="yarn-iss-group" ' + (isDraft ? "" : "disabled") + ">" + UI().escapeHtml(d.work_group || "A") + " 组 ▾</button></div>";
		if (isDraft && d.production_order) {
			html += '<button type="button" class="btn btn-sm btn-primary" id="yarn-iss-load">一键加载可出库纱线</button>';
		}
		html += "</div>";

		const items = d.items || [];
		if (!items.length) {
			html += '<div style="color:#64748b;">请选择生产单后点击【一键加载可出库纱线】（仅显示已入库、质检合格且有库存的纱线）。</div>';
		} else {
			html += '<div style="display:flex;flex-direction:column;gap:8px;">';
			items.forEach((r, idx) => {
				html += '<div style="border:1px solid #e2e8f0;border-radius:8px;padding:9px;background:#f8fafc;">';
				html += '<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;">';
				html += '<div><b>' + UI().escapeHtml(r.composition_summary) + " · " + UI().escapeHtml(r.color_name) + " (缸号 " + UI().escapeHtml(r.dye_lot) + ')</b> <span class="yarn-pill blue">' + UI().escapeHtml(r.shelf_location || "-") + '</span><br><small style="color:#475569;">可用库存：' + Number(r.available_bags || 0) + " 包 / " + Number(r.available_weight_kg || 0).toFixed(2) + " KG</small></div>";
				html += '<div style="display:flex;gap:8px;align-items:center;"><div><label style="font-size:11px;margin:0;">出库包数</label><input type="number" min="0" class="form-control input-sm" style="width:80px;" data-iss-idx="' + idx + '" data-f="issue_bags" value="' + Number(r.issue_bags || 0) + '" ' + (isDraft ? "" : "readonly") + '></div><div><label style="font-size:11px;margin:0;">出库重量(KG)</label><input type="number" min="0" step="0.01" class="form-control input-sm" style="width:100px;" data-iss-idx="' + idx + '" data-f="issue_weight_kg" value="' + Number(r.issue_weight_kg || 0) + '" ' + (isDraft ? "" : "readonly") + "></div></div>";
				html += "</div></div>";
			});
			html += "</div>";
		}

		html += '<div class="yarn-actions">';
		if (isDraft) {
			html += '<button type="button" class="btn btn-default" id="yarn-iss-save">保存草稿</button>';
			html += '<button type="button" class="btn btn-success" id="yarn-iss-submit">纱线主管签字提交</button>';
		} else if (status === "待签收") {
			html += '<button type="button" class="btn btn-success" id="yarn-iss-sign">收货人签字签收 (扣减库存)</button>';
		}
		html += "</div></div></div>";
		$wrap.html(html);

		$wrap.find("#yarn-iss-group").on("click", () => UI().openWorkGroupPicker(frm.doc.work_group, (g) => { frm.set_value("work_group", g); renderIssuePanel(frm); }));
		$wrap.find("#yarn-iss-load").on("click", () => {
			frappe.xcall("yarn_management.yarn_management.doctype.yarn_issue.yarn_issue.get_issuable_yarn_records", { production_order: frm.doc.production_order }).then((recs) => {
				if (!recs || !recs.length) { frappe.msgprint(__("该生产单暂无可出库纱线")); return; }
				frm.clear_table("items");
				recs.forEach((r) => {
					frm.add_child("items", {
						yarn_record: r.name,
						composition_summary: r.composition_summary,
						color_name: r.color_name,
						dye_lot: r.dye_lot,
						yarn_count: r.yarn_count,
						shelf_location: r.shelf_location,
						available_bags: r.current_stock_bags,
						available_weight_kg: r.current_stock_weight_kg,
						// 多款共用的纱几款共用一批：默认不出，按本款实际领用数量填写。
						issue_bags: r.is_shared ? 0 : r.current_stock_bags,
						issue_weight_kg: r.is_shared ? 0 : r.current_stock_weight_kg,
					});
				});
				frm.refresh_field("items");
				renderIssuePanel(frm);
			});
		});
		$wrap.find("[data-iss-idx]").on("change", function () {
			const idx = Number($(this).attr("data-iss-idx"));
			const f = $(this).attr("data-f");
			const row = (frm.doc.items || [])[idx];
			if (!row) return;
			row[f] = f === "issue_bags" ? Math.max(0, parseInt($(this).val() || "0", 10) || 0) : Math.max(0, parseFloat($(this).val() || "0") || 0);
			frm.dirty();
			frm.refresh_field("items");
		});
		$wrap.find("#yarn-iss-save").on("click", () => frm.save());
		$wrap.find("#yarn-iss-submit").on("click", () => {
			(frm.is_new() || frm.is_dirty() ? frm.save() : Promise.resolve()).then(() =>
				UI()
					.openSignaturePad({ title: __("纱线主管签字出库"), askSignerName: true, defaultSignerName: frappe.session.user_fullname || "", doctype: "Yarn Issue", docname: frm.doc.name, filePrefix: "yiss_sup" })
					.then((res) => frappe.xcall("yarn_management.yarn_management.doctype.yarn_issue.yarn_issue.submit_yarn_issue", { name: frm.doc.name, signature_url: res.file_url, signer_name: res.signer_name }))
					.then((doc) => { frappe.show_alert({ message: __("领纱单已提交，等待签收"), indicator: "green" }); UI().applyDoc(frm, doc); })
			);
		});
		$wrap.find("#yarn-iss-sign").on("click", () => {
			UI()
				.openSignaturePad({ title: __("收货人签字签收"), askSignerName: true, signerLabel: __("收货人姓名"), defaultSignerName: frm.doc.receiver_name || frappe.session.user_fullname || "", doctype: "Yarn Issue", docname: frm.doc.name, filePrefix: "yiss_rcv" })
				.then((res) => frappe.xcall("yarn_management.yarn_management.doctype.yarn_issue.yarn_issue.sign_receive_yarn_issue", { name: frm.doc.name, signature_url: res.file_url, receiver_name: res.signer_name }))
				.then((doc) => { frappe.show_alert({ message: __("已签收并自动更新纱线库存"), indicator: "green" }); UI().applyDoc(frm, doc); });
		});
	}

	frappe.ui.form.on("Yarn Issue", {
		refresh(frm) { renderIssuePanel(frm); },
		production_order(frm) {
			if (frm.doc.production_order) {
				frappe.db.get_value("Production Order", frm.doc.production_order, ["style_no", "customer", "factory", "qty"]).then((r) => {
					const d = r && r.message;
					if (d) { frm.set_value("style_no", d.style_no || ""); frm.set_value("customer", d.customer || ""); frm.set_value("factory", d.factory || ""); frm.set_value("order_qty", d.qty || 0); }
					renderIssuePanel(frm);
				});
			}
		},
	});
})();
