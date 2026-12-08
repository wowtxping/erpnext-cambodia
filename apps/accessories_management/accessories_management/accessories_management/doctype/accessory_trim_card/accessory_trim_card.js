(function () {
	"use strict";

	const UI = () => window.AccessoriesUI;

	function renderTrimCardPanel(frm) {
		const $wrap = frm.fields_dict.card_panel_html && frm.fields_dict.card_panel_html.$wrapper;
		if (!$wrap) return;
		UI().injectCommonStyles();

		if (frm.is_new()) {
			$wrap.html('<div class="acc-card"><div style="color:#64748b;">请选择【生产单 / 款号】并保存后，系统将自动载入已到货辅料进行逐项拍照制卡。</div></div>');
			return;
		}

		const d = frm.doc;
		const items = d.items || [];
		const isConfirmed = d.card_status === "已确认";
		const isWaitQa = d.card_status === "待QA确认";
		const editable = d.card_status === "草稿" || d.card_status === "已退回";

		let html = '<div class="acc-panel"><div class="acc-card">';
		html += '<div class="acc-card-head"><div class="acc-card-title">单页辅料确认卡 · ' + UI().escapeHtml(d.style_no || d.production_order) + " (V" + Number(d.card_version || 1) + ")</div>";
		html += UI().statusPill(d.card_status || "草稿") + "</div>";

		if (d.return_reason) {
			html += '<div style="padding:8px 10px;border-radius:8px;background:#fef2f2;border:1px solid #fecaca;color:#991b1b;margin-bottom:10px;">退回原因：' + UI().escapeHtml(d.return_reason) + "</div>";
		}

		if (!items.length) {
			html += '<div style="color:#64748b;">当前暂无已到货辅料，请先在【辅料接收】中录入实收数量，再点击【同步最新已收辅料】。</div>';
		} else {
			html += '<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:10px;">';
			items.forEach((row) => {
				html += '<div style="border:1px solid #cbd5e1;border-radius:10px;padding:10px;background:#f8fafc;display:flex;flex-direction:column;gap:6px;">';
				html += '<div style="display:flex;justify-content:space-between;align-items:center;gap:6px;"><b>' + UI().escapeHtml(row.accessory_type || "") + "</b>" + UI().statusPill(row.qc_status || "待检验") + "</div>";
				html += '<div style="font-size:12px;color:#475569;">规格：' + UI().escapeHtml(row.spec_note || "标准") + " · <strong>实收：" + Number(row.received_qty || 0) + " " + UI().escapeHtml(row.uom || "PCS") + "</strong></div>";
				html += '<div style="height:150px;border:1px dashed #cbd5e1;border-radius:8px;background:#fff;display:flex;align-items:center;justify-content:center;overflow:hidden;">';
				if (row.photo) {
					html += '<img src="' + UI().escapeHtml(row.photo) + '" style="max-width:100%;max-height:148px;object-fit:contain;">';
				} else {
					html += '<span style="color:#94a3b8;font-size:12px;">待拍照</span>';
				}
				html += "</div>";
				if (editable) {
					const recAttr = UI().escapeHtml(row.accessory_record);
					html += '<div style="display:flex;gap:6px;flex-wrap:wrap;">';
					html += '<button type="button" class="btn btn-sm btn-primary" style="flex:1;" data-photo-rec="' + recAttr + '">';
					html += row.photo ? "📷 重新拍照 / 相册" : "📷 拍照制卡 / 相册";
					html += "</button>";
					html += "</div>";
				}
				html += "</div>";
			});
			html += "</div>";
		}

		html += '<div class="acc-actions">';
		html += '<button type="button" class="btn btn-default" id="acc-card-sync">同步最新已收辅料</button>';
		if (editable) {
			html += '<button type="button" class="btn btn-success" id="acc-card-submit">主管签字提交</button>';
		}
		if (isWaitQa) {
			html += '<button type="button" class="btn btn-success" id="acc-card-qa-ok">QA 签字确认</button>';
			html += '<button type="button" class="btn btn-danger" id="acc-card-qa-ret">QA 退回重拍</button>';
		}
		html += '<button type="button" class="btn btn-primary" id="acc-card-pdf">导出单页 A4 辅料卡 PDF</button>';
		if (isConfirmed) {
			html += '<button type="button" class="btn btn-success" id="acc-card-putaway">一键选货位入库</button>';
		}
		html += "</div>";

		if (d.supervisor_signature || d.qa_signature) {
			html += '<div style="display:flex;flex-wrap:wrap;gap:12px;margin-top:12px;padding-top:10px;border-top:1px solid #e2e8f0;">';
			if (d.supervisor_signature) {
				html += '<div><div style="font-size:12px;color:#475569;">主管签名：' + UI().escapeHtml(d.supervisor_signed_by_name || "") + '</div><img src="' + UI().escapeHtml(d.supervisor_signature) + '" style="height:64px;border:1px solid #cbd5e1;border-radius:6px;"></div>';
			}
			if (d.qa_signature) {
				html += '<div><div style="font-size:12px;color:#475569;">QA 确认签名：' + UI().escapeHtml(d.qa_signed_by_name || "") + '</div><img src="' + UI().escapeHtml(d.qa_signature) + '" style="height:64px;border:1px solid #cbd5e1;border-radius:6px;"></div>';
			}
			html += "</div>";
		}

		html += "</div></div>";
		$wrap.html(html);

		$wrap.find("button[data-photo-rec]").on("click", function () {
			const recName = $(this).attr("data-photo-rec");
			if (!window.ErpCamera || !window.ErpCamera.open) {
				frappe.msgprint(__("拍照组件未加载，请刷新页面"));
				return;
			}
			window.ErpCamera.open({
				title: __("辅料制卡拍照"),
				landscape: true,
				doctype: "Accessory Trim Card",
				docname: frm.doc.name,
				filePrefix: "trim_" + recName,
				isPrivate: true,
				onUploaded: (url) =>
					frappe
						.xcall("accessories_management.accessories_management.doctype.accessory_trim_card.accessory_trim_card.save_item_photo", {
							name: frm.doc.name,
							accessory_record: recName,
							photo_url: url,
						})
						.then(() => frm.reload_doc()),
				// 点完成马上关框，后台上传并保存，成功后底部弹「照片已保存」
				background: true,
			});
		});

		$wrap.find("#acc-card-sync").on("click", () => {
			frappe
				.xcall("accessories_management.accessories_management.doctype.accessory_trim_card.accessory_trim_card.sync_trim_card_items", {
					name: frm.doc.name,
				})
				.then((res) => {
					frappe.show_alert({ message: __("已同步，新增 {0} 项", [res.added || 0]), indicator: "green" });
					frm.reload_doc();
				});
		});

		$wrap.find("#acc-card-submit").on("click", () => {
			UI()
				.openSignaturePad({
					title: __("主管签字提交辅料卡"),
					askSignerName: true,
					defaultSignerName: frappe.session.user_fullname || "",
					doctype: "Accessory Trim Card",
					docname: frm.doc.name,
					filePrefix: "trim_sup",
				})
				.then((res) =>
					frappe.xcall("accessories_management.accessories_management.doctype.accessory_trim_card.accessory_trim_card.submit_trim_card", {
						name: frm.doc.name,
						signature_url: res.file_url,
						signer_name: res.signer_name,
					})
				)
				.then((doc) => {
					frappe.show_alert({ message: __("辅料卡已提交，等待 QA 确认"), indicator: "green" });
					UI().applyDoc(frm, doc);
				});
		});

		$wrap.find("#acc-card-qa-ok").on("click", () => {
			UI()
				.openSignaturePad({
					title: __("QA 确认辅料卡"),
					askSignerName: true,
					askRemarks: true,
					remarksLabel: __("QA 备注"),
					doctype: "Accessory Trim Card",
					docname: frm.doc.name,
					filePrefix: "trim_qa",
				})
				.then((res) =>
					frappe.xcall("accessories_management.accessories_management.doctype.accessory_trim_card.accessory_trim_card.qa_confirm_trim_card", {
						name: frm.doc.name,
						action: "确认",
						signature_url: res.file_url,
						qa_remarks: res.remarks,
						signer_name: res.signer_name,
					})
				)
				.then((doc) => {
					frappe.show_alert({ message: __("QA 已确认辅料卡"), indicator: "green" });
					UI().applyDoc(frm, doc);
				});
		});

		$wrap.find("#acc-card-qa-ret").on("click", () => {
			frappe.prompt([{ fieldname: "reason", fieldtype: "Small Text", label: __("退回重拍原因"), reqd: 1 }], (vals) => {
				frappe
					.xcall("accessories_management.accessories_management.doctype.accessory_trim_card.accessory_trim_card.qa_confirm_trim_card", {
						name: frm.doc.name,
						action: "退回",
						qa_remarks: vals.reason,
					})
					.then(() => {
						frappe.show_alert({ message: __("已退回重拍"), indicator: "orange" });
						frm.reload_doc();
					});
			}, __("退回辅料卡"));
		});

		$wrap.find("#acc-card-pdf").on("click", () => {
			const url =
				"/api/method/accessories_management.accessories_management.doctype.accessory_trim_card.accessory_trim_card.download_trim_card_pdf?name=" +
				encodeURIComponent(frm.doc.name);
			window.open(url, "_blank");
		});

		$wrap.find("#acc-card-putaway").on("click", () => {
			const candidates = items
				.filter((r) => ["合格", "特采放行"].includes(r.qc_status) && r.accessory_record)
				.map((r) => r.accessory_record);
			if (!candidates.length) {
				frappe.msgprint(__("暂无质检合格的可入库辅料"));
				return;
			}
			frappe.db
				.get_list("Accessory Record", {
					filters: {
						name: ["in", candidates],
						is_stocked: 0,
						is_closed: 0,
						qc_status: ["in", ["合格", "特采放行"]],
					},
					fields: ["name"],
					limit: candidates.length,
				})
				.then((rows) => {
					const eligible = (rows || []).map((r) => r.name);
					if (!eligible.length) {
						frappe.msgprint(__("当前辅料已全部入库或已结案"));
						return;
					}
					UI().openShelfPickerDialog("", (loc) => {
						frappe
							.xcall("accessories_management.accessories_management.doctype.accessory_record.accessory_record.putaway_records", {
								record_names: eligible,
								shelf_location: loc,
							})
							.then((res) => {
								frappe.show_alert({ message: __("已将 {0} 项辅料入库至 {1}", [(res.updated || []).length, loc]), indicator: "green" });
								frm.reload_doc();
							});
					});
				});
		});
	}

	frappe.ui.form.on("Accessory Trim Card", {
		refresh(frm) {
			renderTrimCardPanel(frm);
		},
	});
})();
