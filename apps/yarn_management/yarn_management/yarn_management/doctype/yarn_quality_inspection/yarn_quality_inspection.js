(function () {
	"use strict";

	const UI = () => window.YarnUI;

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
		frappe
			.xcall("yarn_management.yarn_management.doctype.yarn_quality_inspection.yarn_quality_inspection.get_active_defects")
			.then((defects) => {
				const dlg = new frappe.ui.Dialog({
					title: isChildMode ? __("同包追加疵点") : __("添加疵品与疵点"),
					size: "large",
					fields: [
						{
							fieldtype: "Int",
							fieldname: "item_no",
							label: __("包/筒号"),
							default: defaultItemNo,
						},
						{ fieldtype: "Int", fieldname: "qty", label: __("疵品包数"), default: 1 },
						{ fieldtype: "Int", fieldname: "defect_qty", label: __("疵点点数"), default: 1 },
						{ fieldtype: "Data", fieldname: "remark", label: __("备注") },
						{ fieldtype: "HTML", fieldname: "picker_html" },
					],
				});
				const grades = ["Critical", "Major", "Minor"];
				let activeGrade = "Major";

				function renderList() {
					const $w = dlg.fields_dict.picker_html.$wrapper;
					let html = '<div style="display:flex;gap:6px;margin:8px 0;">';
					grades.forEach((g) => {
						html += '<button type="button" class="btn btn-sm ' + (activeGrade === g ? "btn-primary" : "btn-default") + '" data-grade="' + g + '">' + g + "</button>";
					});
					html += "</div><div style='display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:6px;max-height:46vh;overflow:auto;'>";
					(defects || []).filter((d) => d.category === activeGrade).forEach((d) => {
						html += '<button type="button" class="btn btn-default" style="text-align:left;white-space:normal;padding:8px 10px;" data-defect="' + UI().escapeHtml(d.name) + '"><b>' + UI().escapeHtml(d.defect_name_zh) + "</b><br><small style='color:#64748b;'>" + UI().escapeHtml(d.defect_code) + "</small></button>";
					});
					html += "</div>";
					$w.html(html);
					$w.find("[data-grade]").on("click", function () { activeGrade = $(this).attr("data-grade"); renderList(); });
					$w.find("[data-defect]").on("click", function () {
						const code = $(this).attr("data-defect");
						const def = (defects || []).find((x) => x.name === code);
						if (!def) return;
						const itemNo = Math.max(1, parseInt(dlg.get_value("item_no") || "1", 10) || 1);
						const qty = Math.max(1, parseInt(dlg.get_value("qty") || "1", 10) || 1);
						const dqty = Math.max(qty, parseInt(dlg.get_value("defect_qty") || String(qty), 10) || qty);
						const remark = dlg.get_value("remark") || "";
						const saveDefectRow = (photoUrl) => {
							frm.add_child("defect_log", {
								item_no: itemNo,
								is_child: isChildMode ? 1 : 0,
								defect: def.name,
								defect_name: def.defect_name_zh,
								category: def.category,
								qty: qty,
								defect_qty: dqty,
								photo: photoUrl || "",
								remark: remark,
							});
							frm.refresh_field("defect_log");
							return frm.save().then(() => renderQcPanel(frm));
						};
						dlg.hide();
						if (window.ErpCamera && window.ErpCamera.open) {
							window.ErpCamera.open({
								title: __("拍照记录纱线疵点 / Yarn Defect Photo"),
								landscape: true,
								doctype: "Yarn Quality Inspection",
								docname: frm.doc.name,
								filePrefix: "yarn_qc_defect",
								isPrivate: true,
								skipLabel: __("跳过拍照直接保存"),
								onSkip: () => saveDefectRow(""),
								onUploaded: (url) => saveDefectRow(url),
								// 点完成马上关框，后台上传并保存疵点；放弃上传时疵点照样保存（不带照片）
								background: true,
								detachUpload: true,
								frm: frm,
								onDropped: () => saveDefectRow(""),
							});
						} else {
							saveDefectRow("");
						}
					});
				}
				renderList();
				dlg.onhide = () => setTimeout(() => dlg.$wrapper && dlg.$wrapper.remove(), 250);
				dlg.show();
			});
	}

	function renderQcPanel(frm) {
		const $wrap = frm.fields_dict.qc_panel_html && frm.fields_dict.qc_panel_html.$wrapper;
		if (!$wrap) return;
		UI().injectCommonStyles();

		const d = frm.doc;
		const status = d.inspection_status || "草稿";
		const verdictColor = d.qc_verdict === "FAIL" ? "#dc2626" : d.qc_verdict === "PASS" ? "#15803d" : "#64748b";

		let html = '<div class="yarn-panel"><div class="yarn-card">';
		html += '<div class="yarn-card-head"><div class="yarn-card-title">' + __("纱线 AQL 2.5 与理化指标检验") + ' (' + UI().escapeHtml(d.composition_summary || "") + " · " + __("缸号") + " " + UI().escapeHtml(d.dye_lot || "-") + ")</div>";
		html += '<div style="display:flex;gap:6px;align-items:center;"><button type="button" class="btn btn-xs btn-default" id="yarn-qc-std">' + __("查看/编辑成分标准") + '</button>' + UI().statusPill(status) + "</div></div>";

		html += '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(125px,1fr));gap:8px;margin-bottom:10px;">';
		html += '<div style="padding:8px;border:1px solid #e2e8f0;border-radius:8px;background:#f8fafc;"><div style="font-size:11px;color:#64748b;">' + __("来料批总量") + '</div><div style="font-size:15px;font-weight:800;">' + Number(d.lot_bags || 0) + " " + __("包") + " / " + Number(d.lot_weight_kg || 0).toFixed(2) + " KG</div></div>";
		html += '<div style="padding:8px;border:1px solid #e2e8f0;border-radius:8px;background:#eff6ff;"><div style="font-size:11px;color:#1d4ed8;">' + __("AQL 2.5 应抽检") + '</div><div style="font-size:15px;font-weight:800;color:#1d4ed8;">' + Number(d.aql_sample_bags || 0) + " " + __("包") + " / " + Number(d.aql_sample_weight_kg || 0).toFixed(2) + " KG</div></div>";
		html += '<div style="padding:8px;border:1px solid #e2e8f0;border-radius:8px;background:#f8fafc;"><div style="font-size:11px;color:#64748b;">' + __("允收/拒收(Maj)") + '</div><div style="font-size:15px;font-weight:800;">Ac ' + Number(d.ac_major || 0) + " / Re " + Number(d.re_major || 1) + "</div></div>";
		html += '<div style="padding:8px;border:1px solid #e2e8f0;border-radius:8px;background:#f8fafc;"><div style="font-size:11px;color:#64748b;">' + __("含水/回潮标准") + '</div><div style="font-size:14px;font-weight:800;">' + __("含水") + ' ' + Number(d.standard_moisture_pct || 0).toFixed(2) + "% (" + __("回潮") + " " + Number(d.standard_regain_pct || 0).toFixed(2) + "%)</div></div>";
		html += '<div style="padding:8px;border:1px solid #e2e8f0;border-radius:8px;background:#f8fafc;"><div style="font-size:11px;color:#64748b;">' + __("系统综合判定") + '</div><div style="font-size:16px;font-weight:800;color:' + verdictColor + ';">' + UI().escapeHtml(d.qc_verdict || __("待完成理化检验")) + "</div></div>";
		html += "</div>";

		html += '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px;margin-bottom:10px;">';
		html += '<div style="padding:8px;border:1px solid #e2e8f0;border-radius:8px;"><b>' + __("纱支检验") + '</b><br><small>' + __("偏差") + ' ' + (d.count_deviation_pct != null ? d.count_deviation_pct + "%" : "-") + "</small> " + UI().statusPill(d.count_result || "未填") + "</div>";
		html += '<div style="padding:8px;border:1px solid #e2e8f0;border-radius:8px;"><b>' + __("灰度色卡") + '</b><br><small>' + __("等级") + ' ' + UI().escapeHtml(d.color_gray_grade || "-") + "</small> " + UI().statusPill(d.color_result || "未填") + "</div>";
		html += '<div style="padding:8px;border:1px solid #e2e8f0;border-radius:8px;"><b>' + __("洗水缩率") + '</b><br><small>' + __("长") + ' ' + (d.length_shrinkage_pct != null ? d.length_shrinkage_pct + "%" : "-") + " · " + __("宽") + " " + (d.width_shrinkage_pct != null ? d.width_shrinkage_pct + "%" : "-") + "</small> " + UI().statusPill(d.shrinkage_result || "未填") + "</div>";
		html += '<div style="padding:8px;border:1px solid #e2e8f0;border-radius:8px;"><b>' + __("含水率") + '</b><br><small>' + __("差值") + ' ' + (d.moisture_diff_pct != null ? d.moisture_diff_pct + "%" : "-") + "</small> " + UI().statusPill(d.moisture_result || "未填") + "</div>";
		html += "</div>";

		html += '<div class="yarn-actions">';
		if (status === "草稿") {
			html += '<button type="button" class="btn btn-primary" id="yarn-qc-add-piece">+ ' + __("添加疵品", null, "Yarn Quality Inspection") + '</button>';
			html += '<button type="button" class="btn btn-default" id="yarn-qc-add-child">+ ' + __("同包加疵点") + '</button>';
			html += '<button type="button" class="btn btn-success" id="yarn-qc-submit">' + __("QC 签名提交") + '</button>';
		} else if (status === "待QA审核") {
			html += '<button type="button" class="btn btn-success" id="yarn-qa-pass">' + __("QA 审核通过 (签字)") + '</button>';
			html += '<button type="button" class="btn btn-primary" id="yarn-qa-concession">' + __("QA 特采放行 (签字)") + '</button>';
			html += '<button type="button" class="btn btn-danger" id="yarn-qa-fail">' + __("QA 判不合格 (签字)") + '</button>';
			html += '<button type="button" class="btn btn-default" id="yarn-qa-return">' + __("退回重检") + '</button>';
		}
		html += "</div></div></div>";
		$wrap.html(html);

		$wrap.find("#yarn-qc-std").on("click", () => UI().openFiberStandardsModal(() => {
			if (status === "草稿") frm.save();
		}));
		$wrap.find("#yarn-qc-add-piece").on("click", () => (frm.is_new() ? frm.save() : Promise.resolve()).then(() => openDefectPicker(frm, false)));
		$wrap.find("#yarn-qc-add-child").on("click", () => (frm.is_new() ? frm.save() : Promise.resolve()).then(() => openDefectPicker(frm, true)));
		$wrap.find("#yarn-qc-submit").on("click", () => {
			(frm.is_new() || frm.is_dirty() ? frm.save() : Promise.resolve()).then(() => {
				if (!frm.doc.qc_verdict) {
					frappe.msgprint(__("请填写全部四项理化检验结果"));
					return;
				}
				return UI()
					.openSignaturePad({
						title: __("纱线 QC 检验签名提交"),
						askSignerName: true,
						defaultSignerName: frappe.session.user_fullname || "",
						doctype: "Yarn Quality Inspection",
						docname: frm.doc.name,
						filePrefix: "yarn_qc",
					})
					.then((res) =>
						frappe.xcall("yarn_management.yarn_management.doctype.yarn_quality_inspection.yarn_quality_inspection.submit_yarn_qc_inspection", {
							name: frm.doc.name,
							signature_url: res.file_url,
							signer_name: res.signer_name,
						})
					)
					.then((doc) => {
						frappe.show_alert({ message: __("QC 已签名提交，等待 QA 审核"), indicator: "green" });
						UI().applyDoc(frm, doc);
					});
			});
		});

		function runQa(decision, remarksRequired) {
			UI()
				.openSignaturePad({
					title: __("QA 审核签名 - {0}", [decision]),
					askSignerName: true,
					askRemarks: true,
					remarksRequired: remarksRequired,
					remarksLabel: __("QA 审核意见"),
					doctype: "Yarn Quality Inspection",
					docname: frm.doc.name,
					filePrefix: "yarn_qa",
				})
				.then((res) =>
					frappe.xcall("yarn_management.yarn_management.doctype.yarn_quality_inspection.yarn_quality_inspection.qa_review_yarn_inspection", {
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

		$wrap.find("#yarn-qa-pass").on("click", () => runQa("通过", false));
		$wrap.find("#yarn-qa-concession").on("click", () => runQa("特采放行", true));
		$wrap.find("#yarn-qa-fail").on("click", () => runQa("不合格", false));
		$wrap.find("#yarn-qa-return").on("click", () => {
			frappe.prompt([{ fieldname: "reason", fieldtype: "Small Text", label: __("退回重检原因"), reqd: 1 }], (vals) => {
				frappe
					.xcall("yarn_management.yarn_management.doctype.yarn_quality_inspection.yarn_quality_inspection.qa_review_yarn_inspection", {
						name: frm.doc.name,
						decision: "退回重检",
						qa_remarks: vals.reason,
					})
					.then(() => {
						frappe.show_alert({ message: __("已退回重检"), indicator: "orange" });
						frm.reload_doc();
					});
			}, __("退回重检"));
		});
	}

	const AQL_SIZES = [2, 3, 5, 8, 13, 20, 32, 50, 80, 125, 200, 315, 500, 800, 1250];
	const AQL_LOT_MAX = [8, 15, 25, 50, 90, 150, 280, 500, 1200, 3200, 10000, 35000, 150000, 500000, 1e12];

	function lookupAqlSampleTargets(lotBags, lotWeight, level) {
		const bags = parseInt(lotBags || 0, 10) || 0;
		const weight = parseFloat(lotWeight || 0) || 0;
		const basis = bags > 0 ? bags : Math.max(0, Math.round(weight));
		if (basis <= 0) return { aqlBags: 0, aqlWeight: 0 };
		let idx = AQL_LOT_MAX.length - 1;
		for (let i = 0; i < AQL_LOT_MAX.length; i++) {
			if (basis <= AQL_LOT_MAX[i]) {
				idx = i;
				break;
			}
		}
		const lvl = String(level || "II").trim().toUpperCase();
		if (lvl === "I") idx = Math.max(0, idx - 1);
		else if (lvl === "III") idx = Math.min(AQL_SIZES.length - 1, idx + 1);
		const aqlBags = Math.min(AQL_SIZES[idx], basis);
		const aqlWeight = weight > 0 ? Math.round(Math.min(weight, weight * (aqlBags / basis)) * 100) / 100 : 0;
		return { aqlBags, aqlWeight };
	}

	function syncSampleTargets(frm) {
		if ((frm.doc.inspection_status || "草稿") !== "草稿") return;
		const prevAqlBags = Number(frm.__prev_aql_bags ?? frm.doc.aql_sample_bags ?? 0);
		const prevAqlWeight = Number(frm.__prev_aql_weight ?? frm.doc.aql_sample_weight_kg ?? 0);
		const next = lookupAqlSampleTargets(frm.doc.lot_bags, frm.doc.lot_weight_kg, frm.doc.inspection_level);
		const curSampleBags = Number(frm.doc.sample_bags || 0);
		const curSampleWeight = Number(frm.doc.sample_weight_kg || 0);
		const lotBags = Number(frm.doc.lot_bags || 0);

		frm.set_value("aql_sample_bags", next.aqlBags);
		frm.set_value("aql_sample_weight_kg", next.aqlWeight);
		if (!curSampleBags || curSampleBags === prevAqlBags || (lotBags > 0 && curSampleBags > lotBags)) {
			frm.set_value("sample_bags", next.aqlBags);
		}
		if (!curSampleWeight || Math.abs(curSampleWeight - prevAqlWeight) < 0.01) {
			frm.set_value("sample_weight_kg", next.aqlWeight);
		}
		frm.__prev_aql_bags = next.aqlBags;
		frm.__prev_aql_weight = next.aqlWeight;
		renderQcPanel(frm);
	}

	frappe.ui.form.on("Yarn Quality Inspection", {
		refresh(frm) {
			frm.__prev_aql_bags = Number(frm.doc.aql_sample_bags || 0);
			frm.__prev_aql_weight = Number(frm.doc.aql_sample_weight_kg || 0);
			renderQcPanel(frm);
		},
		lot_bags(frm) { syncSampleTargets(frm); },
		lot_weight_kg(frm) { syncSampleTargets(frm); },
		inspection_level(frm) { syncSampleTargets(frm); },
		sample_bags(frm) {
			const lotBags = Number(frm.doc.lot_bags || 0);
			const sampleBags = Number(frm.doc.sample_bags || 0);
			if (lotBags > 0 && sampleBags > lotBags) {
				frappe.msgprint(__("实际抽检包数 ({0}) 不能大于来料总包数 ({1})", [sampleBags, lotBags]));
			}
		},
		measured_moisture_pct(frm) {
			if (frm.doc.zero_moisture_confirmed && (frm.doc.measured_moisture_pct == null || Number(frm.doc.measured_moisture_pct))) {
				frm.set_value("zero_moisture_confirmed", 0);
			}
		},
	});
})();
