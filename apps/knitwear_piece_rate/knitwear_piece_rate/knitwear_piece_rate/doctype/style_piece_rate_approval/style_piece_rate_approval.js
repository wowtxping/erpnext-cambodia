const LINKING_RATE_UOM = "打（12件）";
const STANDARD_RATE_UOMS = ["", "件", "片", "道"];
const BASE_WORK_GROUP_ROWS = [
	["A", "S", "C", "2", "3"],
	["1", "4", "6", "9", "11"],
	["12", "13", "16", "18", "19", "21"],
	["8", "10", "15", "20"],
];
const LINKING_FINISHING_EXTRA_ROWS = [
	["YX", "SX", "JY", "XT", "SF"],
	["SYM", "FX", "YDJ", "YDC", "JN"],
	["JH", "LF", "GL", "GT", "YF"],
];
const KNITTING_WORK_GROUP_ROWS = [
	["A", "S", "XY", "FX", "DFHD"],
	["FQ", "SYM", "JYF", "XT", "HX"],
	["HT", "HS", "YX", "JH"],
	["GL", "XR", "BL", "ZCZ"],
];
const WORK_GROUP_ROWS = [
	["A", "S", "C", "2", "3"],
	["1", "4", "6", "9", "11"],
	["12", "13", "16", "18", "19", "21"],
	["8", "10", "15", "20"],
	["YX", "SX", "JY", "XT", "SF"],
	["SYM", "FX", "YDJ", "YDC", "JN"],
	["JH", "LF", "GL", "GT", "YF"],
	["XY", "DFHD", "FQ", "JYF", "HX"],
	["HT", "HS", "XR", "BL", "ZCZ"],
];
const WORK_GROUPS = WORK_GROUP_ROWS.reduce((acc, row) => acc.concat(row), []);
const COMBINED_LINKING_SPEC = ["B/C", "B/C-上袖/埋夹", 1];
const LINKING_MAIN_SPEC = [
	["A1", "A1-锁眼", 0],
	["A2", "A2-对膊", 0],
	COMBINED_LINKING_SPEC,
	["B", "B-上袖", 0],
	["C", "C-埋夹", 0],
	["D1", "D1-胸贴", 1],
	["D2", "D2-上领", 1],
	["D3", "D3-口袋", 1],
	["D4", "D4-埋咀", 1],
	["E", "E-查缝", 0],
];
const LINKING_TIAOZHUANG_SPEC = [
	["D4", "D4-拆下栏", 0],
	["E2", "E2-查挑", 0],
	["F", "F-挑撞", 0],
	["F1", "F1-钩线头", 0],
	["G", "G-挑咀", 0],
	["G1", "G1-加针", 0],
	["G2", "G2-挑贴", 0],
	["H", "H-照灯", 0],
	["H2", "H2-照灯", 0],
	["I", "I-补衣", 0],
];

function injectPieceRateStyles() {
	if (!document.getElementById("pra-sign-css")) {
		$("<style id='pra-sign-css'>").html(`
.pra-sample-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; width: 100%; margin-bottom: 6px; }
.pra-photo-col { display: flex; flex-direction: column; gap: 8px; min-width: 0; }
.pra-cam-btn { width: 100%; min-width: 0; min-height: 48px; font-size: 14px; font-weight: 600;
	display: inline-flex; align-items: center; justify-content: center; gap: 4px; padding: 8px 6px; white-space: nowrap; }
.pra-photo-img { width: 100%; height: auto; aspect-ratio: 3 / 4; object-fit: cover;
	border-radius: 8px; border: 1px solid #d1d8dd; cursor: zoom-in; display: block; background: #fafbfc; }
.frappe-control[data-fieldname='linking_items'] .row-check,
.frappe-control[data-fieldname='tiaozhuang_items'] .row-check {
	display: none !important;
}
.frappe-control[data-fieldname='linking_items'] .row-index,
.frappe-control[data-fieldname='tiaozhuang_items'] .row-index {
	left: 0 !important;
	min-width: 36px;
}
.frappe-control[data-fieldname='linking_items'] .col[data-fieldname='unit_price'],
.frappe-control[data-fieldname='tiaozhuang_items'] .col[data-fieldname='unit_price'] {
	flex: 0 0 78px !important;
	min-width: 78px !important;
	max-width: 78px !important;
	width: 78px !important;
	padding-left: 4px !important;
	padding-right: 4px !important;
	font-weight: 600;
}
.frappe-control[data-fieldname='linking_items'] .col[data-fieldname='sub_process'],
.frappe-control[data-fieldname='tiaozhuang_items'] .col[data-fieldname='sub_process'] {
	flex: 0 0 92px !important;
	min-width: 92px !important;
	max-width: 92px !important;
	width: 92px !important;
	padding-left: 4px !important;
	padding-right: 4px !important;
}
.frappe-control[data-fieldname='linking_items'] .col[data-fieldname='is_special'],
.frappe-control[data-fieldname='tiaozhuang_items'] .col[data-fieldname='is_special'] {
	flex: 0 0 54px !important;
	min-width: 54px !important;
	max-width: 54px !important;
	width: 54px !important;
	padding-left: 2px !important;
	padding-right: 2px !important;
	text-align: center;
}
.frappe-control[data-fieldname='supervisor_signature'] .signature-display,
.frappe-control[data-fieldname='manager_signature'] .signature-display {
	padding: 6px;
	background: #fafbfc;
	border: 1px solid #e2e8f0;
	border-radius: 6px;
	display: inline-block;
	width: min(320px, 100%);
	max-width: 100%;
}
.frappe-control[data-fieldname='supervisor_signature'] .signature-display img,
.frappe-control[data-fieldname='manager_signature'] .signature-display img {
	width: 100% !important;
	aspect-ratio: 4 / 3;
	height: auto !important;
	max-height: none !important;
	object-fit: contain;
	display: block;
}
@media (max-width: 767px) {
	.frappe-control[data-fieldname='linking_items'] .grid-body .grid-static-col,
	.frappe-control[data-fieldname='tiaozhuang_items'] .grid-body .grid-static-col,
	.frappe-control[data-fieldname='linking_items'] .grid-body .row-index,
	.frappe-control[data-fieldname='tiaozhuang_items'] .grid-body .row-index {
		min-height: 46px;
		font-size: 14px;
	}
	.frappe-control[data-fieldname='linking_items'] .col[data-fieldname='unit_price'] input,
	.frappe-control[data-fieldname='tiaozhuang_items'] .col[data-fieldname='unit_price'] input {
		font-size: 14px;
		padding: 8px 3px;
	}
	.pra-sample-grid { gap: 8px; }
	.pra-cam-btn { font-size: 13px; padding: 8px 4px; }
	body[data-route^="Form/Style Piece Rate Approval"] .page-indicator-pill {
		display: inline-flex !important;
	}
}
		`).appendTo("head");
	}
}

function clearScreenFreeze() {
	while (frappe.dom && frappe.dom.freeze_count > 0) {
		frappe.dom.unfreeze();
	}
	$("#freeze").remove();
}

/* 签名弹窗：公用模块 ErpSignature.open（signature_compact.js，裁白边 ≤480×240 4 级灰度 PNG）。
 * 签名写进字段后保存；弹窗等保存成功才关，失败可直接重试。服务器保存前再压一次（signature_store）。 */
function promptAndSaveSignature(frm, { fieldname, title, doneLabel, hint }) {
	clearScreenFreeze();
	return window.ErpSignature.open({
		app: "knitwear_piece_rate",
		flow: fieldname,
		doctype: frm.doctype,
		title: title || __("签名"),
		hint: hint || __("请用触屏或鼠标手写签名"),
		okLabel: doneLabel || __("完成签名"),
		okLabelEn: fieldname === "manager_signature" ? "Approve" : "Sign & Submit",
		onConfirm: ({ signature }) => frm.set_value(fieldname, signature).then(() => frm.save()),
	});
}

function promptAndSaveRejection(frm) {
	clearScreenFreeze();
	return new Promise((resolve, reject) => {
		let settled = false;
		const d = frappe.prompt(
			[
				{
					fieldname: "rejection_reason",
					fieldtype: "Small Text",
					label: __("退回原因"),
					reqd: 1,
				},
			],
			(values) => {
				const val = (values.rejection_reason || "").trim();
				if (!val) {
					settled = true;
					reject();
					return;
				}
				frm.set_value("rejection_reason", val)
					.then(() => frm.save())
					.then(() => {
						settled = true;
						resolve();
					})
					.catch((err) => {
						settled = true;
						reject(err);
					});
			},
			__("填写退回原因"),
			__("确认退回")
		);
		if (d && d.$wrapper) {
			d.onhide = () => {
				if (!settled) {
					settled = true;
					reject();
				}
			};
		}
	});
}

function openSamplePhotoZoom(url, label, styleNo) {
	if (!url) return;
	const parts = [label || __("样衣照片"), styleNo].filter(Boolean);
	const dlg = new frappe.ui.Dialog({
		title: parts.join(" · "),
		size: "large",
		fields: [{ fieldtype: "HTML", fieldname: "pic" }],
	});
	dlg.fields_dict.pic.$wrapper.html(
		'<div style="text-align:center"><img src="' +
		frappe.utils.escape_html(url) +
		'" style="max-width:100%;max-height:78vh;height:auto;border-radius:6px"></div>'
	);
	dlg.$wrapper.one("hidden.bs.modal", () => dlg.$wrapper.remove());
	dlg.show();
}

function renderSamplePhotoPanel(frm) {
	const field = frm.fields_dict.sample_photo_panel;
	if (!field || !field.$wrapper) return;
	const state = frm.doc.workflow_state || "草稿";
	const canEdit =
		(state === "草稿" || state === "已退回") &&
		frm.doc.docstatus === 0 &&
		(frm.is_new() || !frappe.workflow.is_read_only(frm.doctype, frm.doc.name));

	const items = [
		{ fieldname: "front_photo", label: __("前幅照片"), btnLabel: __("📷 拍前幅照片") },
		{ fieldname: "back_photo", label: __("后幅照片"), btnLabel: __("📷 拍后幅照片") },
	];

	let html = '<div class="pra-sample-grid">';
	items.forEach((item) => {
		const url = (frm.doc[item.fieldname] || "").trim();
		html += '<div class="pra-photo-col">';
		if (canEdit) {
			html +=
				'<button type="button" class="btn btn-primary pra-cam-btn" data-photo-field="' +
				item.fieldname +
				'" data-photo-label="' +
				frappe.utils.escape_html(item.label) +
				'">' +
				frappe.utils.escape_html(item.btnLabel) +
				' <span style="color:#ffd1d1">*</span></button>';
		}
		if (url) {
			html +=
				'<img class="pra-photo-img" src="' +
				frappe.utils.escape_html(url) +
				'" data-preview-field="' +
				item.fieldname +
				'" data-preview-label="' +
				frappe.utils.escape_html(item.label) +
				'" alt="">';
		}
		html += "</div>";
	});
	html += "</div>";

	field.$wrapper.html(html);
	field.$wrapper.find(".pra-cam-btn").off("click").on("click", function () {
		const targetField = $(this).attr("data-photo-field");
		const photoLabel = $(this).attr("data-photo-label");
		openSampleCamera(frm, targetField, photoLabel);
	});
	field.$wrapper.find(".pra-photo-img").off("click").on("click", function () {
		const targetField = $(this).attr("data-preview-field");
		const photoLabel = $(this).attr("data-preview-label");
		const url = (frm.doc[targetField] || "").trim();
		openSamplePhotoZoom(url, photoLabel, frm.doc.style_no);
	});
}

function openSampleCamera(frm, targetField, photoLabel) {
	injectPieceRateStyles();
	if (!window.ErpCamera || !window.ErpCamera.open) {
		frappe.msgprint(__("拍照组件未加载，请刷新页面"));
		return;
	}
	const prefix = targetField === "back_photo" ? "back" : "front";
	const stylePart = (frm.doc.style_no || "style").replace(/[^\w.-]+/g, "_");
	return window.ErpCamera.open({
		title: __("拍摄{0}", [photoLabel || __("样衣照片")]),
		landscape: false,
		filePrefix: "sample_" + prefix + "_" + stylePart,
		isPrivate: true,
		doctype: !frm.is_new() && frm.doc.name ? frm.doctype : null,
		docname: !frm.is_new() && frm.doc.name ? frm.doc.name : null,
		legacyPrefKey: "knitwear_preferred_rear_cam_id",
		// 点完成马上关框：本地照片先显示，后台上传后只保存这个字段，成功后底部提示「已保存」1 秒
		...window.ErpCamera.photoField(frm, {
			app: "knitwear_piece_rate",
			fieldname: targetField,
			render: () => renderSamplePhotoPanel(frm),
		}),
	});
}

function formatUsdAmount(val) {
	const num = Math.round(flt(val) * 10000) / 10000;
	const fixed = num.toFixed(4);
	return fixed.replace(/(\.\d{2,}?)0+$/, "$1").replace(/\.(\d)$/, ".$10");
}

function computeLinkingSubitemsTotal(frm) {
	let sum = 0;
	[...(frm.doc.linking_items || []), ...(frm.doc.tiaozhuang_items || [])].forEach((row) => {
		const p = flt(row.unit_price);
		if (p > 0) sum += p;
	});
	return Math.round(sum * 10000) / 10000;
}

function computeLinkingTotal(frm) {
	const subTotal = computeLinkingSubitemsTotal(frm);
	const premium = flt(frm.doc.linking_premium);
	const total = subTotal + (premium > 0 ? premium : 0);
	return Math.round(total * 10000) / 10000;
}

function syncLinkingTotalPresentation(frm) {
	if (frm.doc.stage_process !== "缝盘") {
		frm.set_df_property("unit_price", "label", __("单价"));
		frm.set_df_property("unit_price", "description", "");
		return;
	}
	const subTotal = computeLinkingSubitemsTotal(frm);
	const premium = flt(frm.doc.linking_premium);
	const total = computeLinkingTotal(frm);
	if (premium > 0) {
		frm.set_df_property("unit_price", "label", __("缝盘合计单价（含溢价，美元/打·12件）"));
		frm.set_df_property(
			"unit_price",
			"description",
			__("含溢价总价：细项合计 ${0} + 溢价 ${1} = ${2}", [
				formatUsdAmount(subTotal),
				formatUsdAmount(premium),
				formatUsdAmount(total),
			])
		);
	} else {
		frm.set_df_property("unit_price", "label", __("缝盘合计单价（美元/打·12件）"));
		frm.set_df_property("unit_price", "description", "");
	}
}

function recomputeLinkingTotal(frm) {
	if (frm.doc.stage_process !== "缝盘") return;
	const total = computeLinkingTotal(frm);
	if (Math.abs(flt(frm.doc.unit_price) - total) > 0.00005) {
		frm.set_value("unit_price", total);
	}
	syncLinkingTotalPresentation(frm);
}

function getCombinedLinkingRow(frm) {
	const [code, subProcess] = COMBINED_LINKING_SPEC;
	return (frm.doc.linking_items || []).find((row) =>
		row.item_code?.trim() === code || row.sub_process?.trim() === subProcess
	);
}

function ensureFixedSubitemTable(frm, fieldname, spec) {
	const existing = frm.doc[fieldname] || [];
	const expectedCodes = spec.map((s) => s[0]);
	const currentCodes = existing.map((r) => (r.item_code || "").trim());
	const matches =
		currentCodes.length === expectedCodes.length &&
		expectedCodes.every((code, idx) => currentCodes[idx] === code);
	if (matches) return;

	const byCode = new Map();
	const byName = new Map();
	existing.forEach((row) => {
		if (row.item_code) byCode.set(row.item_code.trim(), row);
		if (row.sub_process) byName.set(row.sub_process.trim(), row);
	});
	frm.clear_table(fieldname);
	spec.forEach(([code, subProcess, isSpecial]) => {
		const prev = byCode.get(code) || byName.get(subProcess) || {};
		const row = frm.add_child(fieldname);
		row.item_code = code;
		row.sub_process = subProcess;
		row.is_special = isSpecial;
		row.unit_price = flt(prev.unit_price, 4);
		row.remarks = prev.remarks || "";
	});
	frm.refresh_field(fieldname);
}

function renderLinkingNote(frm, editable) {
	const field = frm.fields_dict.linking_note;
	if (!field || !field.$wrapper) return;
	if (frm.doc.stage_process !== "缝盘") {
		field.$wrapper.empty();
		return;
	}
	let text = editable
		? __("计价单位固定为「美元 / 打（12件）」。带「特殊选填」的 B/C-上袖/埋夹、D1-胸贴、D2-上领、D3-口袋、D4-埋咀 不是每件衣服都有，可不填（不填则在经理审批单中不显示）；所有工序均可暂不填写金额，未填写的工序不会显示在经理审批单中。")
		: __("计价单位：美元 / 打（12件）。未填写的工序已在审批单中隐藏，下方仅展示本次实际提报工序。");
	if (editable && flt(getCombinedLinkingRow(frm)?.unit_price) > 0) {
		text += " " + __("B/C-上袖/埋夹 与 B-上袖、C-埋夹 不能同时计价；如需分开录价，请先清零 B/C 合并价。");
	}
	field.$wrapper.html(
		'<div class="alert alert-info" style="margin-bottom:10px;padding:8px 12px;font-size:13px;">' +
		frappe.utils.escape_html(text) +
		"</div>"
	);
}

function syncLinkingTablesUI(frm, processChanged = false) {
	const process = frm.doc.stage_process;
	const isLinking = process === "缝盘";
	const state = frm.doc.workflow_state || "草稿";
	const lockSpec = state === "已提交" || frm.doc.docstatus === 1;
	const editable = (state === "草稿" || state === "已退回") && frm.doc.docstatus === 0;

	const isKnitting = process === "织机";
	const currentUnit = frm.doc.rate_uom;
	const fixedUnit = isKnitting ? (frm.__pra_saved_knitting_unit || LINKING_RATE_UOM) :
		isLinking ? LINKING_RATE_UOM : "";
	const includeDozen = !processChanged && currentUnit === LINKING_RATE_UOM;
	const options = fixedUnit ? ["", fixedUnit] :
		includeDozen ? [...STANDARD_RATE_UOMS, LINKING_RATE_UOM] : STANDARD_RATE_UOMS;
	frm.set_df_property("rate_uom", "options", options.join("\n"));
	frm.set_df_property("rate_uom", "read_only", fixedUnit || lockSpec ? 1 : 0);
	if (editable && process) {
		const unit = fixedUnit || (!currentUnit || (processChanged && currentUnit === LINKING_RATE_UOM) ? "件" : currentUnit);
		if (unit !== currentUnit) frm.set_value("rate_uom", unit);
	}

	if (isLinking) {
		frm.set_df_property("linking_premium", "read_only", lockSpec ? 1 : 0);
		frm.set_df_property("unit_price", "read_only", 1);

		if (editable) {
			ensureFixedSubitemTable(frm, "linking_items", LINKING_MAIN_SPEC);
			ensureFixedSubitemTable(frm, "tiaozhuang_items", LINKING_TIAOZHUANG_SPEC);
			recomputeLinkingTotal(frm);
		}
		syncLinkingTotalPresentation(frm);

		["linking_items", "tiaozhuang_items"].forEach((fieldname) => {
			const field = frm.fields_dict[fieldname];
			if (field && field.grid) {
				field.grid.cannot_add_rows = true;
				field.grid.cannot_delete_rows = true;
			}
			frm.set_df_property(fieldname, "read_only", lockSpec ? 1 : 0);
			frm.refresh_field(fieldname);
		});
		renderLinkingNote(frm, editable);
	} else {
		if (editable && flt(frm.doc.linking_premium) !== 0) {
			frm.set_value("linking_premium", 0);
		}
		frm.set_df_property("unit_price", "read_only", lockSpec ? 1 : 0);
		syncLinkingTotalPresentation(frm);
		renderLinkingNote(frm, editable);
	}
}

function validateLinkingBeforeSubmit(frm) {
	if (frm.doc.stage_process !== "缝盘") return;
	if (flt(getCombinedLinkingRow(frm)?.unit_price) > 0 &&
		(frm.doc.linking_items || []).some((row) => ["B", "C"].includes(row.item_code) && flt(row.unit_price) > 0)) {
		frappe.throw(__("B/C-上袖/埋夹 与 B-上袖、C-埋夹 不能同时计价，请先清零 B/C-上袖/埋夹的合并价，再分别填写 B-上袖、C-埋夹的单价"));
	}
}

function syncIeMinutesHint(frm) {
	const perPiece = flt(frm.doc.ie_minutes);
	const base = __("每件衣服本工序的标准工时（分钟）；送审前必填");
	const desc = perPiece > 0
		? __("{0}。折合每打（12件）{1} 分钟", [base, flt(perPiece * 12, 2)])
		: base;
	frm.set_df_property("ie_minutes", "description", desc);
}

function validateBeforeSubmit(frm) {
	validateLinkingBeforeSubmit(frm);
	if (!(flt(frm.doc.ie_minutes) > 0)) {
		frappe.throw(__("请先填写 IE时间（标准分钟/件），且须大于 0"));
	}
	const missingPhotos = [];
	if (!(frm.doc.front_photo || "").trim()) missingPhotos.push(__("前幅照片"));
	if (!(frm.doc.back_photo || "").trim()) missingPhotos.push(__("后幅照片"));
	if (missingPhotos.length) {
		frappe.throw(__("请先拍摄并上传样衣必填照片：{0}", [missingPhotos.join("、")]));
	}
}

function checkDuplicateRateWarning(frm) {
	const request = (frm.__pra_duplicate_request || 0) + 1;
	frm.__pra_duplicate_request = request;
	const $wrapper = frm.fields_dict.work_mode?.$wrapper;
	if (!$wrapper) return;
	$wrapper.find(".pra-group-conflict").remove();
	const state = frm.doc.workflow_state || "草稿";
	if (frm.doc.docstatus !== 0 || (state !== "草稿" && state !== "已退回") ||
		!frm.doc.production_order || !frm.doc.stage_process || !frm.doc.work_mode) return;

	frappe.call({
		method: "knitwear_piece_rate.knitwear_piece_rate.doctype.style_piece_rate_approval.style_piece_rate_approval.check_duplicate_rate",
		args: {
			production_order: frm.doc.production_order,
			stage_process: frm.doc.stage_process,
			work_mode: frm.doc.work_mode,
			name: frm.is_new() ? "" : frm.doc.name,
		},
		callback(r) {
			var groups = r.message?.groups || [];
			if (request !== frm.__pra_duplicate_request || !groups.length) return;
			$('<div class="pra-group-conflict small text-danger mt-2" role="status"></div>')
				.text(__("以下组别已有同款同工序的单价审批：{0}", [groups.join("、")])).appendTo($wrapper);
		},
	});
}

function clearStaleSupervisorSignature(frm) {
	const state = frm.doc.workflow_state || "草稿";
	if (
		frm.doc.docstatus === 0 &&
		(state === "草稿" || state === "已退回") &&
		(frm.doc.supervisor_signature || "").trim()
	) {
		return frm.set_value("supervisor_signature", "");
	}
	return Promise.resolve();
}

function getClientAllowedProcesses() {
	if (
		frappe.session.user === "Administrator" ||
		frappe.user.has_role("System Manager") ||
		frappe.user.has_role("Piece Rate Requester")
	) {
		return ["织机", "缝盘", "后整"];
	}
	const roleMap = [
		["Piece Rate Knitting Supervisor", "织机"],
		["Piece Rate Linking Supervisor", "缝盘"],
		["Piece Rate Finishing Supervisor", "后整"],
	];
	return roleMap.filter(([role]) => frappe.user.has_role(role)).map(([, proc]) => proc);
}

async function handleSubmitRateClick(frm) {
	try {
		validateBeforeSubmit(frm);
		if (frm.is_new() || frm.is_dirty()) {
			await frm.save();
		}
		if (!(frm.doc.supervisor_signature || "").trim()) {
			await promptAndSaveSignature(frm, {
				fieldname: "supervisor_signature",
				title: __("主管签名 · 提交单价"),
				doneLabel: __("完成并提交"),
				hint: __("请主管手写签名后点击「完成并提交」"),
			});
		}
		frappe.dom.freeze(__("正在提交审批..."));
		let doc;
		try {
			doc = await frappe.xcall("frappe.model.workflow.apply_workflow", {
				doc: frm.doc,
				action: "送审",
			});
		} catch (err) {
			if (
				frm.doc.docstatus === 0 &&
				(frm.doc.workflow_state || "草稿") !== "已提交" &&
				(frm.doc.supervisor_signature || "").trim()
			) {
				try {
					await frm.set_value("supervisor_signature", "");
					await frm.save();
				} catch (_ignore) {
					// Preserve original workflow error.
				}
			}
			throw err;
		}
		frappe.model.sync(doc);
		await frm.refresh();
		frappe.show_alert({ message: __("单价已签名并提交审批"), indicator: "green" });
	} finally {
		frappe.dom.unfreeze();
	}
}

async function handleApproveRateClick(frm) {
	if (frm.is_dirty()) {
		await frm.save();
	}
	if (!(frm.doc.manager_signature || "").trim()) {
		await promptAndSaveSignature(frm, {
			fieldname: "manager_signature",
			title: __("经理签名 · 审批批准"),
			doneLabel: __("完成审批"),
			hint: __("请审批经理手写签名后点击「完成审批」"),
		});
	}
	frappe.dom.freeze(__("正在完成审批..."));
	try {
		const doc = await frappe.xcall("frappe.model.workflow.apply_workflow", {
			doc: frm.doc,
			action: "批准",
		});
		frappe.model.sync(doc);
		await frm.refresh();
		frappe.show_alert({ message: __("计件单价已审批批准"), indicator: "green" });
	} finally {
		frappe.dom.unfreeze();
	}
}

async function handleRejectRateClick(frm) {
	if (frm.is_dirty()) {
		await frm.save();
	}
	if (!(frm.doc.rejection_reason || "").trim()) {
		await promptAndSaveRejection(frm);
	}
	frappe.dom.freeze(__("正在退回..."));
	try {
		const doc = await frappe.xcall("frappe.model.workflow.apply_workflow", {
			doc: frm.doc,
			action: "退回",
		});
		frappe.model.sync(doc);
		await frm.refresh();
		frappe.show_alert({ message: __("已退回给主管修改"), indicator: "orange" });
	} finally {
		frappe.dom.unfreeze();
	}
}

function userCanApprove(frm) {
	const user = frappe.session.user;
	return (
		user === "Administrator" ||
		frappe.user.has_role("System Manager") ||
		frappe.user.has_role("Piece Rate Manager")
	);
}

function resolveUserFullName(frm, userId, onloadKey) {
	const onloadName = frm.doc.__onload && frm.doc.__onload[onloadKey];
	if (onloadName) return onloadName;
	if (!userId) return "";
	return (frappe.user && frappe.user.full_name && frappe.user.full_name(userId)) || userId;
}

function renderSignerNames(frm) {
	const pairs = [
		{
			fieldname: "supervisor_signature",
			baseLabel: __("主管签字"),
			name: resolveUserFullName(frm, frm.doc.submitted_by || frm.doc.owner, "submitted_by_fullname"),
		},
		{
			fieldname: "manager_signature",
			baseLabel: __("经理签字"),
			name: resolveUserFullName(frm, frm.doc.approved_by, "approved_by_fullname"),
		},
	];
	pairs.forEach(({ fieldname, baseLabel, name }) => {
		const hasSig = Boolean((frm.doc[fieldname] || "").trim());
		const newLabel = hasSig && name ? `${baseLabel}（${name}）` : baseLabel;
		frm.set_df_property(fieldname, "label", newLabel);
		const ctrl = frm.fields_dict[fieldname];
		if (ctrl && ctrl.set_label) {
			ctrl.set_label(newLabel);
		}
		if (ctrl && ctrl.$wrapper) {
			ctrl.$wrapper.find(".pra-signer-name").remove();
		}
	});
}

function syncTopRightSubmitButton(frm) {
	const state = frm.doc.workflow_state || "草稿";
	const canSubmitDraft =
		(state === "草稿" || state === "已退回") &&
		frm.doc.docstatus === 0 &&
		!frm.is_new() &&
		!frm.is_dirty() &&
		!frappe.workflow.is_read_only(frm.doctype, frm.doc.name);

	if (canSubmitDraft) {
		frm.page.clear_actions_menu();
		frm.page.set_primary_action(__("提交"), () => handleSubmitRateClick(frm));
		frm.page.btn_primary.removeClass("hide");
	}
}

function resolveDefaultGroupSet(stageProcess) {
	return String(stageProcess || "").trim() === "织机" ? "knitting" : "linking_finishing";
}

function openWorkGroupPicker(frm) {
	const selected = new Set((frm.doc.work_mode || "").split(",").map((group) => group.trim()).filter(Boolean));
	let activeTab = resolveDefaultGroupSet(frm.doc.stage_process);
	const dlg = new frappe.ui.Dialog({
		title: __("选择组别"),
		primary_action_label: __("确认"),
		async primary_action() {
			if (!selected.size) return;
			await frm.set_value("work_mode", WORK_GROUPS.filter((group) => selected.has(group)).join(","));
			dlg.hide();
		},
		fields: [{ fieldtype: "HTML", fieldname: "body" }],
	});
	const $wrap = dlg.fields_dict.body.$wrapper;
	const $summary = $('<div class="text-muted pra-group-selection" aria-live="polite"></div>')
		.css({ "overflow-wrap": "anywhere", "margin-bottom": "10px" });
	function updateSelection() {
		const groups = WORK_GROUPS.filter((group) => selected.has(group));
		$summary.text(__("已选 {0} 组", [groups.length]) + (groups.length ? " · " + groups.join("、") : ""));
		dlg.get_primary_btn().prop("disabled", groups.length === 0);
	}

	function appendRows($grid, rows) {
		rows.forEach((row) => {
			const $row = $('<div class="pra-group-row"></div>')
				.css({
					display: "grid",
					"grid-template-columns": "repeat(" + row.length + ",minmax(0,1fr))",
					gap: "6px",
					width: "100%",
				})
				.appendTo($grid);
			row.forEach((g) => {
				const $button = $('<button type="button" class="btn"></button>')
					.attr("aria-pressed", String(selected.has(g)))
					.addClass(selected.has(g) ? "btn-primary" : "btn-default")
					.css({
						"min-height": "46px",
						"min-width": "0",
						padding: "0 2px",
						"font-size": "14px",
						"font-weight": "600",
						width: "100%",
					})
					.text(g)
					.on("click", () => {
						if (selected.has(g)) selected.delete(g);
						else selected.add(g);
						const active = selected.has(g);
						$button.attr("aria-pressed", String(active))
							.toggleClass("btn-primary", active).toggleClass("btn-default", !active);
						updateSelection();
					})
					.appendTo($row);
			});
		});
	}

	function renderBody() {
		$wrap.empty().append($summary);
		const $tabs = $('<div class="pra-group-tabs" style="display:flex;gap:8px;margin-bottom:10px;flex-wrap:wrap;"></div>').appendTo($wrap);
		[
			{ key: "linking_finishing", label: __("缝盘后整组别") },
			{ key: "knitting", label: __("织机组别") },
		].forEach((tab) => {
			$('<button type="button" class="btn btn-sm"></button>')
				.attr("data-group-tab", tab.key)
				.addClass(activeTab === tab.key ? "btn-primary" : "btn-default")
				.css({ flex: "1 1 0", "min-height": "38px", "font-size": "13.5px", "font-weight": "600" })
				.text(tab.label)
				.on("click", () => {
					activeTab = tab.key;
					renderBody();
				})
				.appendTo($tabs);
		});

		const $grid = $('<div class="pra-group-grid" style="display:flex;flex-direction:column;gap:8px;padding:4px 0;width:100%;"></div>').appendTo($wrap);
		if (activeTab === "knitting") {
			if (KNITTING_WORK_GROUP_ROWS.length) {
				appendRows($grid, KNITTING_WORK_GROUP_ROWS);
			} else {
				$('<div class="text-muted" style="font-size:12px;padding:2px 0;"></div>')
					.text(__("织机专属组别待补充，当前展示基础组别"))
					.appendTo($grid);
				appendRows($grid, BASE_WORK_GROUP_ROWS);
			}
		} else {
			appendRows($grid, BASE_WORK_GROUP_ROWS);
			appendRows($grid, LINKING_FINISHING_EXTRA_ROWS);
		}
	}

	dlg.$wrapper.one("hidden.bs.modal", () => dlg.$wrapper.remove());
	renderBody();
	updateSelection();
	dlg.show();
}

function bindWorkGroupPicker(frm) {
	const field = frm.fields_dict && frm.fields_dict.work_mode;
	if (!field || !field.$input) return;
	field.$input.attr("readonly", "readonly").attr("placeholder", __("点击多选组别")).css("cursor", "pointer");
	if (field.$input.data("praGroupPickerBound")) return;
	field.$input.data("praGroupPickerBound", 1);
	field.$input.on("click", () => {
		const state = frm.doc.workflow_state || "草稿";
		if (frm.doc.docstatus !== 0 || (state && state !== "草稿" && state !== "已退回")) return;
		openWorkGroupPicker(frm);
	});
}

frappe.ui.form.on("Style Piece Rate Approval", {
	setup(frm) {
		frm.set_query("currency", () => ({
			filters: { name: "USD", enabled: 1 },
		}));
	},

	refresh(frm) {
		injectPieceRateStyles();
		frm.clear_custom_buttons();

		if (frm.states && !frm.__pra_states_hooked) {
			frm.__pra_states_hooked = true;
			const origSetupBtn = frm.states.setup_btn.bind(frm.states);
			frm.states.setup_btn = function (actionAdded) {
				origSetupBtn(actionAdded);
				syncTopRightSubmitButton(frm);
			};
		}

		if (frm.is_new() && !frm.doc.effective_date) {
			frm.set_value("effective_date", frappe.datetime.get_today());
		}
		if (window.knitwearDraftBackGuard) {
			window.knitwearDraftBackGuard.sync(frm);
		}
		renderSamplePhotoPanel(frm);
		bindWorkGroupPicker(frm);

		const state = frm.doc.workflow_state || "草稿";
		const specFields = [
			"production_order",
			"stage_process",
			"work_mode",
			"supplier",
			"rate_uom",
			"currency",
			"linking_premium",
			"unit_price",
			"ie_minutes",
			"effective_date",
			"remarks",
			"front_photo",
			"back_photo",
		];

		if (frm.is_new() || state === "草稿" || state === "已退回") {
			const procs = getClientAllowedProcesses();
			if (procs.length && procs.length < 3) {
				frm.set_df_property("stage_process", "options", [""].concat(procs).join("\n"));
				if (!frm.doc.stage_process && procs.length === 1) {
					frm.set_value("stage_process", procs[0]);
				}
			}
		}

		// Lock commercial/price fields and sample photos once submitted; signatures are popup-only.
		const lockSpec = state === "已提交" || frm.doc.docstatus === 1;
		specFields.forEach((f) => frm.set_df_property(f, "read_only", lockSpec ? 1 : 0));
		if (frm.is_new() || !frm.is_dirty()) {
			frm.__pra_saved_knitting_unit = !frm.is_new() && frm.doc.stage_process === "织机"
				? frm.doc.rate_uom : "";
		}
		syncLinkingTablesUI(frm);
		syncIeMinutesHint(frm);
		frm.set_df_property("supervisor_signature", "read_only", 1);
		frm.set_df_property("manager_signature", "read_only", 1);
		frm.set_df_property("rejection_reason", "read_only", state === "已提交" ? 0 : 1);

		if (state === "已提交" && frm.doc.docstatus === 0 && userCanApprove(frm)) {
			frm.add_custom_button(__("审批批准"), () => handleApproveRateClick(frm));
			frm.change_custom_button_type(__("审批批准"), null, "primary");
			frm.add_custom_button(__("退回"), () => handleRejectRateClick(frm));
			frm.change_custom_button_type(__("退回"), null, "danger");
		}
		if (!frm.is_new() && frm.doc.docstatus === 0 && frappe.model.can_delete(frm.doctype)) {
			const canDeleteDraft = userCanApprove(frm) || state === "草稿" || state === "已退回";
			if (canDeleteDraft) {
				frm.add_custom_button(__("删除草稿"), () => frm.savetrash());
			}
		}
		syncTopRightSubmitButton(frm);
		renderSignerNames(frm);
		setTimeout(() => renderSignerNames(frm), 150);

		frm.set_intro(null);
		const indicatorColors = {
			草稿: "gray",
			已提交: "orange",
			已批准: "green",
			已退回: "red",
		};
		if (frm.page && frm.page.set_indicator) {
			frm.page.set_indicator(__(state), indicatorColors[state] || "gray");
		}
		if (state === "草稿") {
			const intro = frm.is_new() || frm.is_dirty()
				? __("请先拍摄样衣「前幅照片」与「后幅照片」（必填）并填好单价，点击右上角「保存」后即可触屏签名提交。")
				: __("草稿已保存：点击右上角「提交」即可弹出触屏签名框完成送审。");
			frm.set_intro(intro, "blue");
		} else if (state === "已提交") {
			frm.set_intro(
				__("已提交待经理审批：可点击前幅/后幅图片预览样衣，确认后点击「审批批准」签字通过，或点击「退回」填写原因退回主管修改。"),
				"orange"
			);
		} else if (state === "已退回") {
			const reason = frm.doc.rejection_reason || __("未填写");
			frm.set_intro(__("已退回原因：{0}。修改保存后点击右上角「提交」重新触屏签名送审。", [reason]), "red");
		} else if (state === "已批准" && frm.doc.docstatus === 1) {
			frm.set_intro(
				__("已批准锁定版本 v{0}（{1}）。", [
					frm.doc.version_no || 1,
					frm.doc.effective_date || "",
				]),
				"green"
			);
		}
		checkDuplicateRateWarning(frm);
	},

	production_order(frm) {
		checkDuplicateRateWarning(frm);
	},

	stage_process(frm) {
		syncLinkingTablesUI(frm, true);
		checkDuplicateRateWarning(frm);
	},

	unit_price(frm) {
		clearStaleSupervisorSignature(frm);
	},

	rate_uom(frm) {
		clearStaleSupervisorSignature(frm);
	},

	ie_minutes(frm) {
		clearStaleSupervisorSignature(frm);
		if (flt(frm.doc.ie_minutes) < 0) {
			frappe.msgprint(__("IE时间不能为负数"));
			frm.set_value("ie_minutes", 0);
			return;
		}
		syncIeMinutesHint(frm);
	},

	linking_premium(frm) {
		if (frm.doc.stage_process !== "缝盘") return;
		clearStaleSupervisorSignature(frm);
		if (flt(frm.doc.linking_premium) < 0) {
			frappe.msgprint(__("缝盘溢价不能为负数"));
			frm.set_value("linking_premium", 0);
			return;
		}
		recomputeLinkingTotal(frm);
	},

	work_mode(frm) {
		clearStaleSupervisorSignature(frm);
		checkDuplicateRateWarning(frm);
	},

	linking_items_add(frm) {
		clearStaleSupervisorSignature(frm);
	},

	linking_items_remove(frm) {
		clearStaleSupervisorSignature(frm);
	},

	tiaozhuang_items_add(frm) {
		clearStaleSupervisorSignature(frm);
	},

	tiaozhuang_items_remove(frm) {
		clearStaleSupervisorSignature(frm);
	},

	effective_date(frm) {
		checkDuplicateRateWarning(frm);
	},

	front_photo(frm) {
		renderSamplePhotoPanel(frm);
	},

	back_photo(frm) {
		renderSamplePhotoPanel(frm);
	},

	before_workflow_action(frm) {
		const action = frm.selected_workflow_action;
		if (action === "送审") {
			clearScreenFreeze();
			validateBeforeSubmit(frm);
			if (!(frm.doc.supervisor_signature || "").trim()) {
				return promptAndSaveSignature(frm, {
					fieldname: "supervisor_signature",
					title: __("主管签名 · 提交单价"),
					doneLabel: __("完成并提交"),
					hint: __("请主管手写签名后点击「完成并提交」"),
				}).then(() => frappe.dom.freeze(__("正在提交审批...")));
			}
			frappe.dom.freeze(__("正在提交审批..."));
			return;
		}
		if (action === "批准" && !(frm.doc.manager_signature || "").trim()) {
			clearScreenFreeze();
			return promptAndSaveSignature(frm, {
				fieldname: "manager_signature",
				title: __("经理签名 · 审批批准"),
				doneLabel: __("完成审批"),
				hint: __("请审批经理手写签名后点击「完成审批」"),
			}).then(() => frappe.dom.freeze(__("正在完成审批...")));
		}
		if (action === "退回" && !(frm.doc.rejection_reason || "").trim()) {
			clearScreenFreeze();
			return promptAndSaveRejection(frm).then(() => frappe.dom.freeze(__("正在退回...")));
		}
	},
});

frappe.ui.form.on("Style Piece Rate Linking Item", {
	unit_price(frm) {
		clearStaleSupervisorSignature(frm);
		recomputeLinkingTotal(frm);
	},
});
