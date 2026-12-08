(function () {
	"use strict";

	const UI = () => window.YarnUI;

	function renderShadePanel(frm) {
		const $wrap = frm.fields_dict.card_panel_html && frm.fields_dict.card_panel_html.$wrapper;
		if (!$wrap) return;
		UI().injectCommonStyles();

		if (frm.is_new()) {
			$wrap.html('<div class="yarn-card"><div style="color:#64748b;">请选择存在同色多缸号的【生产单 / 款号】与【颜色】并保存，系统将自动载入各缸号进行合织灯箱对色。</div></div>');
			return;
		}

		const d = frm.doc;
		const status = d.card_status || "草稿";
		const editable = status === "草稿" || status === "已退回";

		let html = '<div class="yarn-panel"><div class="yarn-card">';
		html += '<div class="yarn-card-head"><div class="yarn-card-title">缸差对色表 · ' + UI().escapeHtml(d.style_no || d.production_order) + " · " + UI().escapeHtml(d.color_name || "") + "</div>";
		html += UI().statusPill(status) + "</div>";

		html += '<div style="margin-bottom:10px;"><strong>参与对比缸号（' + (d.lots || []).length + " 个）：</strong>";
		(d.lots || []).forEach((r) => {
			html += '<span class="yarn-pill blue" style="margin-right:6px;">缸号 ' + UI().escapeHtml(r.dye_lot) + " (" + Number(r.received_weight_kg || 0).toFixed(1) + "KG)</span>";
		});
		html += "</div>";

		html += '<div style="border:1px dashed #94a3b8;border-radius:10px;padding:12px;text-align:center;background:#f8fafc;margin-bottom:10px;">';
		if (d.lightbox_photo) {
			html += '<img src="' + UI().escapeHtml(d.lightbox_photo) + '" style="max-width:100%;max-height:240px;object-fit:contain;border-radius:6px;">';
		} else {
			html += '<div style="color:#64748b;padding:24px 0;">请把两种或多种缸片织到一起，放到灯箱下拍照上传</div>';
		}
		if (editable) {
			html +=
				'<div style="margin-top:8px;display:flex;justify-content:center;gap:8px;flex-wrap:wrap;">' +
				'<button type="button" class="btn btn-sm btn-primary" id="yarn-shade-photo-btn">📷 灯箱合织缸片拍照 / 相册</button>' +
				"</div>";
		}
		html += "</div>";

		html += '<div class="yarn-actions">';
		if (editable) {
			html += '<button type="button" class="btn btn-default" id="yarn-shade-save">保存草稿</button>';
			html += '<button type="button" class="btn btn-success" id="yarn-shade-submit">QC 签字提交</button>';
		} else if (status === "待QA确认") {
			html += '<button type="button" class="btn btn-success" id="yarn-shade-qa-ok">QA 签字确认</button>';
			html += '<button type="button" class="btn btn-danger" id="yarn-shade-qa-ret">QA 退回重拍</button>';
		}
		html += '<button type="button" class="btn btn-primary" id="yarn-shade-pdf">导出缸差对色卡 A4 PDF</button>';
		html += "</div></div></div>";
		$wrap.html(html);

		$wrap.find("#yarn-shade-photo-btn").on("click", function () {
			if (!window.ErpCamera || !window.ErpCamera.open) {
				frappe.msgprint(__("拍照组件未加载，请刷新页面"));
				return;
			}
			window.ErpCamera.open({
				title: __("灯箱合织缸片拍照"),
				landscape: true,
				doctype: "Yarn Shade Lot Card",
				docname: frm.doc.name,
				filePrefix: "yarn_shade",
				isPrivate: true,
				// 点完成马上关框：本地照片先显示，后台上传后只保存这个字段，成功后底部提示「已保存」1 秒
				...window.ErpCamera.photoField(frm, {
					app: "yarn_management",
					fieldname: "lightbox_photo",
					render: () => renderShadePanel(frm),
				}),
			});
		});
		$wrap.find("#yarn-shade-save").on("click", () => frm.save());
		$wrap.find("#yarn-shade-submit").on("click", () => {
			(frm.is_dirty() ? frm.save() : Promise.resolve()).then(() =>
				UI()
					.openSignaturePad({
						title: __("QC 提交缸差对色表"),
						askSignerName: true,
						defaultSignerName: frappe.session.user_fullname || "",
						doctype: "Yarn Shade Lot Card",
						docname: frm.doc.name,
						filePrefix: "shade_qc",
					})
					.then((res) =>
						frappe.xcall("yarn_management.yarn_management.doctype.yarn_shade_lot_card.yarn_shade_lot_card.submit_shade_card", {
							name: frm.doc.name,
							signature_url: res.file_url,
							signer_name: res.signer_name,
						})
					)
					.then((doc) => {
						frappe.show_alert({ message: __("缸差表已提交，等待 QA 确认"), indicator: "green" });
						UI().applyDoc(frm, doc);
					})
			);
		});
		$wrap.find("#yarn-shade-qa-ok").on("click", () => {
			UI()
				.openSignaturePad({
					title: __("QA 确认缸差对色表"),
					askSignerName: true,
					askRemarks: true,
					doctype: "Yarn Shade Lot Card",
					docname: frm.doc.name,
					filePrefix: "shade_qa",
				})
				.then((res) =>
					frappe.xcall("yarn_management.yarn_management.doctype.yarn_shade_lot_card.yarn_shade_lot_card.qa_confirm_shade_card", {
						name: frm.doc.name,
						action: "确认",
						signature_url: res.file_url,
						qa_remarks: res.remarks,
						signer_name: res.signer_name,
					})
				)
				.then((doc) => {
					frappe.show_alert({ message: __("QA 已确认缸差对色表"), indicator: "green" });
					UI().applyDoc(frm, doc);
				});
		});
		$wrap.find("#yarn-shade-qa-ret").on("click", () => {
			frappe.prompt([{ fieldname: "reason", fieldtype: "Small Text", label: __("退回重拍原因"), reqd: 1 }], (vals) => {
				frappe
					.xcall("yarn_management.yarn_management.doctype.yarn_shade_lot_card.yarn_shade_lot_card.qa_confirm_shade_card", {
						name: frm.doc.name,
						action: "退回",
						qa_remarks: vals.reason,
					})
					.then(() => frm.reload_doc());
			}, __("退回缸差表"));
		});
		$wrap.find("#yarn-shade-pdf").on("click", () => {
			window.open(
				"/api/method/yarn_management.yarn_management.doctype.yarn_shade_lot_card.yarn_shade_lot_card.download_shade_card_pdf?name=" +
					encodeURIComponent(frm.doc.name),
				"_blank"
			);
		});
	}

	frappe.ui.form.on("Yarn Shade Lot Card", {
		refresh(frm) { renderShadePanel(frm); },
	});
})();
