(function () {
	"use strict";
	if (window.__acc_qc_form_loaded) return;
	window.__acc_qc_form_loaded = true;

	const UI = () => window.AccessoriesUI;

	function openDefectPicker(frm, isChildMode) {
		const groups = (frm.doc.defect_log || []).filter((row) => !Number(row.is_child) && Number(row.item_no) > 0);
		if (isChildMode && !groups.length) {
			frappe.msgprint(__("请先添加疵品，再追加同组疵点"));
			return;
		}
		const defaultItemNo = groups.reduce((next, row) => {
			const start = Number(row.item_no);
			return Math.max(next, isChildMode ? start : start + Math.max(1, Number(row.qty) || 1));
		}, 1);
		UI().openTrilingualDefectFlow({
			title: isChildMode ? __("同件追加疵点") : __("添加疵品与疵点"),
			accessoryType: frm.doc.accessory_type || "",
			doctype: "Accessory Quality Inspection",
			docname: frm.doc.name,
			onSave(payload) {
				frm.add_child("defect_log", {
					item_no: defaultItemNo,
					is_child: isChildMode ? 1 : 0,
					defect: payload.defect.name,
					defect_name: payload.defect.defect_name_zh,
					category: payload.defect.category,
					qty: payload.qty,
					defect_qty: payload.defect_qty,
					photo: payload.photo || "",
					remark: payload.remark || "",
				});
				frm.refresh_field("defect_log");
				return frm.save().then(() => renderQcPanel(frm));
			},
		});
	}

	function applyInspectionPlan(frm, opts) {
		if (!frm.doc.accessory_record) return Promise.resolve();
		if (frm.__acc_plan_skip) return Promise.resolve();
		if ((frm.doc.inspection_status || "草稿") !== "草稿") return Promise.resolve();
		const resetLot = Boolean(opts && opts.resetLot);
		const resetSample = Boolean(opts && opts.resetSample);
		const seq = (frm.__acc_plan_seq || 0) + 1;
		frm.__acc_plan_seq = seq;
		return frappe
			.xcall(
				"accessories_management.accessories_management.doctype.accessory_quality_inspection.accessory_quality_inspection.preview_inspection_plan",
				{
					accessory_record: frm.doc.accessory_record,
					inspection_level: frm.doc.inspection_level || "II",
					lot_qty: resetLot ? 0 : frm.doc.lot_qty || 0,
					sample_size: resetSample ? 0 : frm.doc.sample_size || 0,
					aql_major: frm.doc.aql_major || 2.5,
					aql_minor: frm.doc.aql_minor || 4.0,
				}
			)
			.then((plan) => {
				if (seq !== frm.__acc_plan_seq) return;
				frm.__acc_plan_skip = true;
				return Promise.all([
					frm.set_value("lot_qty", plan.lot_qty),
					frm.set_value("aql_sample_size", plan.aql_sample_size),
					frm.set_value("sample_size", plan.sample_size),
					frm.set_value("ac_major", plan.ac_major),
					frm.set_value("re_major", plan.re_major),
					frm.set_value("ac_minor", plan.ac_minor),
					frm.set_value("re_minor", plan.re_minor),
				]).then(() => {
					frm.__acc_plan_skip = false;
					renderQcPanel(frm);
				});
			})
			.catch(() => {
				frm.__acc_plan_skip = false;
			});
	}

	function renderQcPanel(frm) {
		const $wrap = frm.fields_dict.qc_panel_html && frm.fields_dict.qc_panel_html.$wrapper;
		if (!$wrap) return;
		UI().injectCommonStyles();

		const d = frm.doc;
		const status = d.inspection_status || "草稿";
		const verdictColor = d.qc_verdict === "FAIL" ? "#dc2626" : "#15803d";

		let html = '<div class="acc-panel"><div class="acc-card">';
		html += '<div class="acc-card-head"><div class="acc-card-title">' + __("AQL 2.5 辅料质检") + ' (' + UI().escapeHtml(d.accessory_type || "") + ")</div>";
		html += UI().statusPill(status) + "</div>";

		html += '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:8px;margin-bottom:10px;">';
		html += '<div style="padding:8px;border:1px solid #e2e8f0;border-radius:8px;background:#f8fafc;"><div style="font-size:11px;color:#64748b;">' + __("来料总数") + '</div><div style="font-size:16px;font-weight:800;">' + Number(d.lot_qty || 0) + "</div></div>";
		html += '<div style="padding:8px;border:1px solid #e2e8f0;border-radius:8px;background:#eff6ff;"><div style="font-size:11px;color:#1d4ed8;">' + __("AQL 2.5 抽检数") + '</div><div style="font-size:16px;font-weight:800;color:#1d4ed8;">' + Number(d.sample_size || d.aql_sample_size || 0) + "</div></div>";
		html += '<div style="padding:8px;border:1px solid #e2e8f0;border-radius:8px;background:#f8fafc;"><div style="font-size:11px;color:#64748b;">' + __("允收/拒收(Maj)") + '</div><div style="font-size:15px;font-weight:800;">Ac ' + Number(d.ac_major || 0) + " / Re " + Number(d.re_major || 1) + "</div></div>";
		html += '<div style="padding:8px;border:1px solid #e2e8f0;border-radius:8px;background:#f8fafc;"><div style="font-size:11px;color:#64748b;">' + __("缺陷统计(C/Maj/Min)") + '</div><div style="font-size:15px;font-weight:800;">' + Number(d.critical_count || 0) + " / " + Number(d.major_count || 0) + " / " + Number(d.minor_count || 0) + "</div></div>";
		html += '<div style="padding:8px;border:1px solid #e2e8f0;border-radius:8px;background:#f8fafc;"><div style="font-size:11px;color:#64748b;">' + __("系统判定") + '</div><div style="font-size:16px;font-weight:800;color:' + verdictColor + ';">' + UI().escapeHtml(d.qc_verdict || "-") + "</div></div>";
		html += "</div>";

		html += '<div class="acc-actions">';
		if (status === "草稿") {
			html += '<button type="button" class="btn btn-primary" id="acc-qc-add-piece">+ ' + __("添加疵品", null, "Accessory Quality Inspection") + '</button>';
			html += '<button type="button" class="btn btn-default" id="acc-qc-add-child">+ ' + __("同件加疵点") + '</button>';
			html += '<button type="button" class="btn btn-success" id="acc-qc-submit">' + __("QC 签名提交") + '</button>';
		} else if (status === "待QA审核") {
			html += '<button type="button" class="btn btn-success" id="acc-qa-pass">' + __("QA 审核通过 (签字)") + '</button>';
			html += '<button type="button" class="btn btn-primary" id="acc-qa-concession">' + __("QA 特采放行 (签字)") + '</button>';
			html += '<button type="button" class="btn btn-danger" id="acc-qa-fail">' + __("QA 判不合格 (签字)") + '</button>';
			html += '<button type="button" class="btn btn-default" id="acc-qa-return">' + __("退回重检") + '</button>';
		}
		if (d.production_order) {
			html += '<button type="button" class="btn btn-default" id="acc-qc-to-card">' + __("前往辅料卡") + '</button>';
		}
		html += "</div>";

		if (d.qc_signature || d.qa_signature) {
			html += '<div style="display:flex;flex-wrap:wrap;gap:12px;margin-top:12px;padding-top:10px;border-top:1px solid #e2e8f0;">';
			if (d.qc_signature) {
				html += '<div><div style="font-size:12px;color:#475569;">' + __("QC 签名") + '：' + UI().escapeHtml(d.qc_signed_by_name || "") + '</div><img src="' + UI().escapeHtml(d.qc_signature) + '" style="height:64px;border:1px solid #cbd5e1;border-radius:6px;"></div>';
			}
			if (d.qa_signature) {
				html += '<div><div style="font-size:12px;color:#475569;">' + __("QA 审核") + '（' + UI().escapeHtml(__(d.qa_decision || "")) + "）：" + UI().escapeHtml(d.qa_signed_by_name || "") + '</div><img src="' + UI().escapeHtml(d.qa_signature) + '" style="height:64px;border:1px solid #cbd5e1;border-radius:6px;"></div>';
			}
			html += "</div>";
		}

		html += "</div></div>";
		$wrap.html(html);

		$wrap.find("#acc-qc-add-piece").on("click", () => {
			const ensure = frm.is_new() ? frm.save() : Promise.resolve();
			ensure.then(() => openDefectPicker(frm, false));
		});
		$wrap.find("#acc-qc-add-child").on("click", () => {
			const ensure = frm.is_new() ? frm.save() : Promise.resolve();
			ensure.then(() => openDefectPicker(frm, true));
		});
		$wrap.find("#acc-qc-submit").on("click", () => {
			const ensure = frm.is_new() || frm.is_dirty() ? frm.save() : Promise.resolve();
			ensure.then(() =>
				UI()
					.openSignaturePad({
						title: __("QC 检验签名提交"),
						askSignerName: true,
						defaultSignerName: frappe.session.user_fullname || "",
						doctype: "Accessory Quality Inspection",
						docname: frm.doc.name,
						filePrefix: "acc_qc",
					})
					.then((res) =>
						frappe.xcall("accessories_management.accessories_management.doctype.accessory_quality_inspection.accessory_quality_inspection.submit_qc_inspection", {
							name: frm.doc.name,
							signature_url: res.file_url,
							signer_name: res.signer_name,
						})
					)
					.then((doc) => {
						frappe.show_alert({ message: __("QC 已签名提交，等待 QA 审核"), indicator: "green" });
						UI().applyDoc(frm, doc);
					})
			);
		});

		function runQaDecision(decision, remarksRequired) {
			UI()
				.openSignaturePad({
					title: __("QA 审核签名 - {0}", [decision]),
					askSignerName: true,
					askRemarks: true,
					remarksRequired: remarksRequired,
					remarksLabel: __("QA 审核意见"),
					doctype: "Accessory Quality Inspection",
					docname: frm.doc.name,
					filePrefix: "acc_qa",
				})
				.then((res) =>
					frappe.xcall("accessories_management.accessories_management.doctype.accessory_quality_inspection.accessory_quality_inspection.qa_review_inspection", {
						name: frm.doc.name,
						decision: decision,
						signature_url: res.file_url,
						qa_remarks: res.remarks,
						signer_name: res.signer_name,
					})
				)
				.then((doc) => {
					frappe.show_alert({ message: __("QA 审核完成：{0}", [decision]), indicator: "green" });
					UI().applyDoc(frm, doc);
				});
		}

		$wrap.find("#acc-qa-pass").on("click", () => runQaDecision("通过", false));
		$wrap.find("#acc-qa-concession").on("click", () => runQaDecision("特采放行", true));
		$wrap.find("#acc-qa-fail").on("click", () => runQaDecision("不合格", false));
		$wrap.find("#acc-qa-return").on("click", () => {
			frappe.prompt([{ fieldname: "reason", fieldtype: "Small Text", label: __("退回重检原因"), reqd: 1 }], (vals) => {
				frappe
					.xcall("accessories_management.accessories_management.doctype.accessory_quality_inspection.accessory_quality_inspection.qa_review_inspection", {
						name: frm.doc.name,
						decision: "退回重检",
						qa_remarks: vals.reason,
					})
					.then(() => {
						frappe.show_alert({ message: __("已退回 QC 重检"), indicator: "orange" });
						frm.reload_doc();
					});
			}, __("退回重检"));
		});
		$wrap.find("#acc-qc-to-card").on("click", () => {
			frappe
				.xcall("accessories_management.accessories_management.doctype.accessory_trim_card.accessory_trim_card.get_or_create_trim_card", {
					production_order: frm.doc.production_order,
				})
				.then((name) => frappe.set_route("Form", "Accessory Trim Card", name));
		});
	}

	frappe.ui.form.on("Accessory Quality Inspection", {
		refresh(frm) {
			renderQcPanel(frm);
			const draft = (frm.doc.inspection_status || "草稿") === "草稿";
			if (draft && frm.doc.accessory_record && (!Number(frm.doc.lot_qty || 0) || !Number(frm.doc.aql_sample_size || 0))) {
				applyInspectionPlan(frm, { resetLot: true, resetSample: true });
			}
		},
		accessory_record(frm) {
			if (frm.doc.accessory_record) {
				frm.__acc_plan_skip = false;
				applyInspectionPlan(frm, { resetLot: true, resetSample: true }).then(() => frm.dirty());
			}
		},
		inspection_level(frm) {
			if (!frm.__acc_plan_skip) applyInspectionPlan(frm, { resetSample: true });
		},
		lot_qty(frm) {
			if (!frm.__acc_plan_skip) applyInspectionPlan(frm, { resetSample: true });
		},
		sample_size(frm) {
			if (!frm.__acc_plan_skip) applyInspectionPlan(frm);
		},
		aql_major(frm) {
			if (!frm.__acc_plan_skip) applyInspectionPlan(frm);
		},
		aql_minor(frm) {
			if (!frm.__acc_plan_skip) applyInspectionPlan(frm);
		},
	});
})();
