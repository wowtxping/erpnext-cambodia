(function () {
	"use strict";

	const UI = () => window.AccessoriesUI;

	function renderReturnPanel(frm) {
		const $wrap = frm.fields_dict.return_panel_html && frm.fields_dict.return_panel_html.$wrapper;
		if (!$wrap) return;
		UI().injectCommonStyles();

		const d = frm.doc;
		const status = d.return_status || "草稿";
		const isDraft = status === "草稿";

		let html = '<div class="acc-panel"><div class="acc-card">';
		html += '<div class="acc-card-head"><div class="acc-card-title">车间余料退仓（品牌保护核销） · ' + UI().escapeHtml(d.style_no || d.production_order || "请选择生产单") + "</div>";
		html += UI().statusPill(status) + "</div>";

		html += '<div style="display:flex;flex-wrap:wrap;align-items:center;gap:10px;margin-bottom:10px;">';
		html += '<div><strong>退料组别：</strong><button type="button" class="btn btn-sm btn-default" id="acc-ret-group" ' + (isDraft ? "" : "disabled") + ">" + UI().escapeHtml(d.work_group || "A") + " 组 ▾</button></div>";
		if (isDraft && d.production_order) {
			html += '<button type="button" class="btn btn-sm btn-primary" id="acc-ret-load">加载本款已领辅料</button>';
		}
		html += "</div>";

		const items = d.items || [];
		if (!items.length) {
			html += '<div style="color:#64748b;">请选择生产单后点击【加载本款已领辅料】。退回数量可为 0（用于品牌保护清零核销）。</div>';
		} else {
			html += '<div style="display:flex;flex-direction:column;gap:8px;">';
			items.forEach((r, idx) => {
				html += '<div style="border:1px solid #e2e8f0;border-radius:8px;padding:9px;background:#f8fafc;">';
				html += '<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;">';
				html += '<div><b>' + UI().escapeHtml(r.accessory_type) + '</b> <span class="acc-pill gray">累计已领 ' + Number(r.issued_qty || 0) + " " + UI().escapeHtml(r.uom || "PCS") + "</span></div>";
				html += '<div style="display:flex;align-items:center;gap:6px;"><label style="margin:0;font-size:12px;">退回数量</label><input type="number" min="0" max="' + Number(r.issued_qty || 0) + '" class="form-control input-sm" style="width:100px;" data-ret-idx="' + idx + '" data-field="return_qty" value="' + Number(r.return_qty || 0) + '" ' + (isDraft ? "" : "readonly") + ">";
				if (isDraft) {
					html += '<button type="button" class="btn btn-xs btn-default" data-zero-idx="' + idx + '">无余料(0)</button>';
				}
				html += "</div></div>";
				html += '<div style="margin-top:6px;"><input type="text" class="form-control input-sm" placeholder="品牌保护 / 余料处理说明（如：全部用完 / 剪标销毁 / 退回封存）" data-ret-idx="' + idx + '" data-field="brand_protection_note" value="' + UI().escapeHtml(r.brand_protection_note || "") + '" ' + (isDraft ? "" : "readonly") + "></div>";
				html += "</div>";
			});
			html += "</div>";
		}

		html += '<div class="acc-actions">';
		if (isDraft) {
			html += '<button type="button" class="btn btn-default" id="acc-ret-save">保存草稿</button>';
			html += '<button type="button" class="btn btn-success" id="acc-ret-submit">退料人签字提交</button>';
		} else if (status === "待仓库签收") {
			html += '<button type="button" class="btn btn-success" id="acc-ret-confirm">仓库签字确认并结案</button>';
		}
		html += "</div>";

		if (d.returner_signature || d.receiver_signature) {
			html += '<div style="display:flex;flex-wrap:wrap;gap:12px;margin-top:12px;padding-top:10px;border-top:1px solid #e2e8f0;">';
			if (d.returner_signature) {
				html += '<div><div style="font-size:12px;color:#475569;">退料人：' + UI().escapeHtml(d.returner_name || "") + '</div><img src="' + UI().escapeHtml(d.returner_signature) + '" style="height:64px;border:1px solid #cbd5e1;border-radius:6px;"></div>';
			}
			if (d.receiver_signature) {
				html += '<div><div style="font-size:12px;color:#475569;">仓库签收：' + UI().escapeHtml(d.receiver_signed_by_name || "") + '</div><img src="' + UI().escapeHtml(d.receiver_signature) + '" style="height:64px;border:1px solid #cbd5e1;border-radius:6px;"></div>';
			}
			html += "</div>";
		}

		html += "</div></div>";
		$wrap.html(html);

		$wrap.find("#acc-ret-group").on("click", () => {
			UI().openWorkGroupPicker(frm.doc.work_group, (g) => {
				frm.set_value("work_group", g);
				renderReturnPanel(frm);
			});
		});

		$wrap.find("#acc-ret-load").on("click", () => {
			frappe
				.xcall("accessories_management.accessories_management.doctype.accessory_return.accessory_return.get_returnable_records", {
					production_order: frm.doc.production_order,
				})
				.then((recs) => {
					if (!recs || !recs.length) {
						frappe.msgprint(__("该生产单暂无已出库且未结案的辅料记录"));
						return;
					}
					frm.clear_table("items");
					recs.forEach((r) => {
						frm.add_child("items", {
							accessory_record: r.name,
							accessory_type: r.accessory_type,
							shelf_location: r.shelf_location,
							issued_qty: r.issued_qty,
							return_qty: 0,
							uom: r.uom,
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
			row.return_qty = 0;
			if (!row.brand_protection_note) row.brand_protection_note = "生产耗尽，无余料";
			frm.dirty();
			frm.refresh_field("items");
			renderReturnPanel(frm);
		});

		$wrap.find("[data-ret-idx]").on("change", function () {
			const idx = Number($(this).attr("data-ret-idx"));
			const field = $(this).attr("data-field");
			const row = (frm.doc.items || [])[idx];
			if (!row) return;
			row[field] = field === "return_qty" ? Math.max(0, parseInt($(this).val() || "0", 10) || 0) : $(this).val();
			frm.dirty();
			frm.refresh_field("items");
		});

		$wrap.find("#acc-ret-save").on("click", () => frm.save());
		$wrap.find("#acc-ret-submit").on("click", () => {
			const ensure = frm.is_new() || frm.is_dirty() ? frm.save() : Promise.resolve();
			ensure.then(() =>
				UI()
					.openSignaturePad({
						title: __("车间退料人签名"),
						askSignerName: true,
						signerLabel: __("退料人姓名"),
						defaultSignerName: frm.doc.returner_name || frappe.session.user_fullname || "",
						doctype: "Accessory Return",
						docname: frm.doc.name,
						filePrefix: "ret_ws",
					})
					.then((res) =>
						frappe.xcall("accessories_management.accessories_management.doctype.accessory_return.accessory_return.submit_return", {
							name: frm.doc.name,
							signature_url: res.file_url,
							returner_name: res.signer_name,
						})
					)
					.then((doc) => {
						frappe.show_alert({ message: __("退仓单已提交，等待仓库签收"), indicator: "green" });
						UI().applyDoc(frm, doc);
					})
			);
		});

		$wrap.find("#acc-ret-confirm").on("click", () => {
			UI()
				.openSignaturePad({
					title: __("仓库主管签收退仓并结案"),
					askSignerName: true,
					defaultSignerName: frappe.session.user_fullname || "",
					doctype: "Accessory Return",
					docname: frm.doc.name,
					filePrefix: "ret_sup",
				})
				.then((res) =>
					frappe.xcall("accessories_management.accessories_management.doctype.accessory_return.accessory_return.confirm_return", {
						name: frm.doc.name,
						signature_url: res.file_url,
						signer_name: res.signer_name,
					})
				)
				.then((doc) => {
					frappe.show_alert({ message: __("退仓已完成并更新库存与结案状态"), indicator: "green" });
					UI().applyDoc(frm, doc);
				});
		});
	}

	frappe.ui.form.on("Accessory Return", {
		refresh(frm) {
			renderReturnPanel(frm);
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
					renderReturnPanel(frm);
				});
			}
		},
	});
})();
