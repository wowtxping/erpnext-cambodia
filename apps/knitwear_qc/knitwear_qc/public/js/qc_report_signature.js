/* QC 巡检/测试/核查报告：点「提交」先弹 QC 触屏签名，签完直接提交。
 * 签名框用公用模块 ErpSignature.open（signature_compact.js）：裁白边、≤480×240、4 级灰度 PNG，
 * 跟提交请求一起发（不再单独 upload_file），后台 signature_store.store_inline_signatures 存成文件。
 * 后台 knitwear_qc.qc_report_signature.require_qc_signature 再拦一次没有签名的提交。 */
(() => {
	"use strict";
	if (typeof frappe === "undefined" || window.__qcReportSignatureInstalled) return;
	window.__qcReportSignatureInstalled = true;
	frappe.provide("frappe.qc_report_sign");

	// 必须与 knitwear_qc/qc_report_signature.py 的 REPORT_DOCTYPES 一致（有测试校验）
	const REPORT_DOCTYPES = [
		"QC Knitting Patrol Report",
		"QC Linking Patrol Report",
		"QC Label Patrol Report",
		"QC Seam Inspection Report",
		"QC Linking Light Inspection",
		"QC Wash Process Sheet",
		"QC Washing Patrol Report",
		"QC Button Pull Test Record",
		"QC Pre-Final Inspection",
		"QC Pre-Final Light Inspection",
		"QC Pressing Measurement Report",
		"QC Recheck Report",
		"QC Final Inspection",
		"QC Packing Tag Audit",
		"QC Nine-Point Test Report",
		"QC Needle Detection Report",
		"QC Garment Moisture Test Report",
		"QC Panel Inspection Report",
	];
	frappe.qc_report_sign.doctypes = REPORT_DOCTYPES;

	// 带签名一起保存/提交：成功 resolve，失败 reject（弹窗恢复可点）
	frappe.qc_report_sign.save_with_signature = function (frm, fieldname, signature, action) {
		frm.set_value(fieldname, signature);
		return new Promise((resolve, reject) => {
			frm.save(action, resolve, null, () => reject(new Error("cancelled")));
		});
	};

	frappe.qc_report_sign.open = function (frm) {
		return window.ErpSignature.open({
			app: "knitwear_qc",
			flow: "qc_report_submit",
			doctype: frm.doctype,
			title: __("QC 签名 QC Signature"),
			hint: __("QC 请用触屏或鼠标签名后提交 / QC: please sign with your finger or mouse to submit"),
			clearLabel: __("清除 Clear"),
			okLabel: __("完成并提交 Sign & Submit"),
			busyLabel: __("提交中… Submitting…"),
			onConfirm: ({ signature }) =>
				frappe.qc_report_sign.save_with_signature(frm, "qc_signature", signature, "Submit"),
		}).catch(() => {});
	};

	// 点「提交」时跳过 Frappe 的「永久提交？」确认，直接弹签名（与质检单一致）
	function installDirectSubmit(frm) {
		if (frm.__qc_rsign_direct_submit) return;
		frm.__qc_rsign_direct_submit = true;
		frm.savesubmit = function (btn, callback, on_error) {
			const me = this;
			return new Promise((resolve) => {
				me.validate_form_action("Submit");
				frappe.validated = true;
				me.script_manager.trigger("before_submit").then(() => {
					if (!frappe.validated) return me.handle_save_fail(btn, on_error);
					me.save(
						"Submit",
						(r) => {
							if (r.exc) {
								me.handle_save_fail(btn, on_error);
								return;
							}
							frappe.utils.play_sound("submit");
							callback && callback();
							me.script_manager.trigger("on_submit").then(() => resolve(me));
						},
						btn,
						() => me.handle_save_fail(btn, on_error)
					);
				});
			});
		};
	}

	// 只读的签名字段默认只显示文件路径，这里改成显示签名图片
	function showSignaturePreview(frm) {
		const field = frm.fields_dict.qc_signature;
		if (!field || !field.$wrapper) return;
		const $wrap = field.$wrapper;
		$wrap.find(".qc-rsign-preview").remove();
		const url = frm.doc.qc_signature;
		$wrap.find(".control-value, .like-disabled-input").toggle(!url);
		if (!url) return;
		$('<img class="qc-rsign-preview">')
			.attr({ src: url, alt: __("QC 签名") })
			.css({ display: "block", width: "100%", maxWidth: "240px", aspectRatio: "4 / 3", objectFit: "contain",
				background: "#fff", border: "1px solid #d1d8dd", borderRadius: "8px", marginTop: "4px" })
			.appendTo($wrap.find(".control-input-wrapper").first().length
				? $wrap.find(".control-input-wrapper").first() : $wrap);
	}

	const handlers = {
		refresh(frm) {
			installDirectSubmit(frm);
			showSignaturePreview(frm);
		},
		qc_signature(frm) {
			showSignaturePreview(frm);
		},
		before_submit(frm) {
			if (frm.doc.qc_signature) return;
			frappe.validated = false;
			frappe.qc_report_sign.open(frm);
		},
	};
	REPORT_DOCTYPES.forEach((doctype) => frappe.ui.form.on(doctype, handlers));
	// app 内的报告（如特殊工序报告）在自己的脚本里注册
	frappe.qc_report_sign.register = (doctype) => frappe.ui.form.on(doctype, handlers);
})();
