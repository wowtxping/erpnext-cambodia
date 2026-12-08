(function () {
	"use strict";

	const UI = () => window.AccessoriesUI;

	function renderIssuePanel(frm) {
		const $wrap = frm.fields_dict.issue_panel_html && frm.fields_dict.issue_panel_html.$wrapper;
		if (!$wrap) return;
		UI().injectCommonStyles();

		const d = frm.doc;
		const status = d.issue_status || "草稿";
		const isDraft = status === "草稿";

		let html = '<div class="acc-panel"><div class="acc-card">';
		html += '<div class="acc-card-head"><div class="acc-card-title">辅料出库领料 · ' + UI().escapeHtml(d.style_no || d.production_order || "请选择生产单") + "</div>";
		html += UI().statusPill(status) + "</div>";

		html += '<div style="display:flex;flex-wrap:wrap;align-items:center;gap:10px;margin-bottom:10px;">';
		html += '<div><strong>领料组别：</strong><button type="button" class="btn btn-sm btn-default" id="acc-iss-group" ' + (isDraft ? "" : "disabled") + ">" + UI().escapeHtml(d.work_group || "A") + " 组 ▾</button></div>";
		if (isDraft && d.production_order) {
			html += '<button type="button" class="btn btn-sm btn-primary" id="acc-iss-load">一键加载可出库辅料</button>';
		}
		html += "</div>";

		const items = d.items || [];
		if (!items.length) {
			html += '<div style="color:#64748b;">请选择生产单后点击【一键加载可出库辅料】（仅显示已入库、质检通过且有库存的辅料）。</div>';
		} else {
			html += '<div style="display:flex;flex-direction:column;gap:8px;">';
			items.forEach((r, idx) => {
				html += '<div style="border:1px solid #e2e8f0;border-radius:8px;padding:9px;background:#f8fafc;display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;">';
				html += '<div><b>' + UI().escapeHtml(r.accessory_type) + '</b> <span class="acc-pill blue">' + UI().escapeHtml(r.shelf_location || "-") + '</span><br><small style="color:#475569;">' + (isDraft ? "可用库存：" : "出库后库存：") + Number(r.available_qty || 0) + " " + UI().escapeHtml(r.uom || "PCS") + "</small></div>";
				html += '<div style="display:flex;align-items:center;gap:6px;"><label style="margin:0;font-size:12px;">出库数量</label><input type="number" min="0" max="' + Number(r.available_qty || 0) + '" class="form-control input-sm" style="width:110px;" data-iss-idx="' + idx + '" value="' + Number(r.issue_qty || 0) + '" ' + (isDraft ? "" : "readonly") + "></div>";
				html += "</div>";
			});
			html += "</div>";
		}

		html += '<div class="acc-actions">';
		if (isDraft) {
			html += '<button type="button" class="btn btn-default" id="acc-iss-save">保存草稿</button>';
			html += '<button type="button" class="btn btn-success" id="acc-iss-submit">仓库主管签字出库</button>';
		} else if (status === "在途") {
			html += '<button type="button" class="btn btn-success" id="acc-iss-sign">收货人签字签收</button>';
		}
		html += "</div>";
		if (status === "草稿") {
			html += '<div style="margin-top:8px;font-size:12px;color:#64748b;">仓库主管签字出库后立即扣减库存，出库单变为【在途】，收货人签收后变为【已签收】。</div>';
		} else if (status === "在途") {
			html += '<div class="acc-iss-transit" style="margin-top:8px;padding:8px 10px;border-radius:8px;background:#eff6ff;color:#1d4ed8;font-size:13px;">'
				+ (d.stock_deducted ? "已出库，库存已扣减" : "已出库（旧单据，签收时扣减库存）")
				+ "，等待收货人签收。</div>";
		}

		if (d.supervisor_signature || d.receiver_signature) {
			html += '<div style="display:flex;flex-wrap:wrap;gap:12px;margin-top:12px;padding-top:10px;border-top:1px solid #e2e8f0;">';
			if (d.supervisor_signature) {
				html += '<div><div style="font-size:12px;color:#475569;">仓库主管：' + UI().escapeHtml(d.supervisor_signed_by_name || "") + '</div><img src="' + UI().escapeHtml(d.supervisor_signature) + '" style="height:64px;border:1px solid #cbd5e1;border-radius:6px;"></div>';
			}
			if (d.receiver_signature) {
				html += '<div><div style="font-size:12px;color:#475569;">收货人：' + UI().escapeHtml(d.receiver_name || "") + '</div><img src="' + UI().escapeHtml(d.receiver_signature) + '" style="height:64px;border:1px solid #cbd5e1;border-radius:6px;"></div>';
			}
			html += "</div>";
		}

		html += "</div></div>";
		$wrap.html(html);

		$wrap.find("#acc-iss-group").on("click", () => {
			UI().openWorkGroupPicker(frm.doc.work_group, (g) => {
				frm.set_value("work_group", g);
				renderIssuePanel(frm);
			});
		});

		$wrap.find("#acc-iss-load").on("click", () => {
			frappe
				.xcall("accessories_management.accessories_management.doctype.accessory_issue.accessory_issue.get_issuable_records", {
					production_order: frm.doc.production_order,
				})
				.then((recs) => {
					if (!recs || !recs.length) {
						frappe.msgprint(__("该生产单暂无已入库且质检合格的可出库辅料"));
						return;
					}
					frm.clear_table("items");
					recs.forEach((r) => {
						frm.add_child("items", {
							accessory_record: r.name,
							accessory_type: r.accessory_type,
							shelf_location: r.shelf_location,
							available_qty: r.current_stock_qty,
							issue_qty: r.current_stock_qty,
							uom: r.uom,
						});
					});
					frm.refresh_field("items");
					renderIssuePanel(frm);
				});
		});

		$wrap.find("[data-iss-idx]").on("change", function () {
			const idx = Number($(this).attr("data-iss-idx"));
			const row = (frm.doc.items || [])[idx];
			if (!row) return;
			row.issue_qty = Math.max(0, parseInt($(this).val() || "0", 10) || 0);
			frm.dirty();
			frm.refresh_field("items");
		});

		$wrap.find("#acc-iss-save").on("click", () => frm.save());
		$wrap.find("#acc-iss-submit").on("click", () => {
			const ensure = frm.is_new() || frm.is_dirty() ? frm.save() : Promise.resolve();
			ensure.then(() =>
				UI()
					.openSignaturePad({
						title: __("仓库主管签字出库"),
						askSignerName: true,
						defaultSignerName: frappe.session.user_fullname || "",
						doctype: "Accessory Issue",
						docname: frm.doc.name,
						filePrefix: "iss_sup",
					})
					.then((res) =>
						frappe.xcall("accessories_management.accessories_management.doctype.accessory_issue.accessory_issue.submit_issue", {
							name: frm.doc.name,
							signature_url: res.file_url,
							signer_name: res.signer_name,
						})
					)
					.then((doc) => {
						frappe.show_alert({ message: __("已出库并扣减库存，出库单在途，等待收货人签收"), indicator: "green" });
						UI().applyDoc(frm, doc);
					})
			);
		});

		$wrap.find("#acc-iss-sign").on("click", () => {
			UI()
				.openSignaturePad({
					title: __("收货人签字签收"),
					askSignerName: true,
					signerLabel: __("收货人姓名"),
					defaultSignerName: frm.doc.receiver_name || frappe.session.user_fullname || "",
					doctype: "Accessory Issue",
					docname: frm.doc.name,
					filePrefix: "iss_rcv",
				})
				.then((res) =>
					frappe.xcall("accessories_management.accessories_management.doctype.accessory_issue.accessory_issue.sign_receive_issue", {
						name: frm.doc.name,
						signature_url: res.file_url,
						receiver_name: res.signer_name,
					})
				)
				.then((doc) => {
					frappe.show_alert({ message: __("收货人已签收"), indicator: "green" });
					UI().applyDoc(frm, doc);
				});
		});
	}

	frappe.ui.form.on("Accessory Issue", {
		refresh(frm) {
			renderIssuePanel(frm);
		},
		production_order(frm) {
			if (frm.doc.production_order) {
				frappe.db.get_value("Production Order", frm.doc.production_order, ["style_no", "customer", "factory", "qty"]).then((r) => {
					const d = r && r.message;
					if (d) {
						frm.set_value("style_no", d.style_no || "");
						frm.set_value("customer", d.customer || "");
						frm.set_value("factory", d.factory || "");
						frm.set_value("order_qty", d.qty || 0);
					}
					renderIssuePanel(frm);
				});
			}
		},
	});
})();
