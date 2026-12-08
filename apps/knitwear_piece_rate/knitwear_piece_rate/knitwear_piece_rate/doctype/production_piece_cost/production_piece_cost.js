const PPC_BASE_WORK_GROUP_ROWS = [
	["A", "S", "C", "2", "3"],
	["1", "4", "6", "9", "11"],
	["12", "13", "16", "18", "19", "21"],
	["8", "10", "15", "20"],
];
const PPC_LINKING_FINISHING_EXTRA_ROWS = [
	["YX", "SX", "JY", "XT", "SF"],
	["SYM", "FX", "YDJ", "YDC", "JN"],
	["JH", "LF", "GL", "GT", "YF"],
];
const PPC_KNITTING_WORK_GROUP_ROWS = [
	["A", "S", "XY", "FX", "DFHD"],
	["FQ", "SYM", "JYF", "XT", "HX"],
	["HT", "HS", "YX", "JH"],
	["GL", "XR", "BL", "ZCZ"],
];
const PPC_WORK_GROUP_ROWS = [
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
const PPC_WORK_GROUPS = PPC_WORK_GROUP_ROWS.reduce((acc, row) => acc.concat(row), []);

function resolvePpcDefaultGroupSet(stageProcess) {
	return String(stageProcess || "").trim() === "织机" ? "knitting" : "linking_finishing";
}

function openPpcWorkGroupPicker(frm) {
	const cur = (frm.doc.work_mode || "").trim();
	let activeTab = resolvePpcDefaultGroupSet(frm.doc.stage_process);
	const dlg = new frappe.ui.Dialog({
		title: __("选择组别"),
		fields: [{ fieldtype: "HTML", fieldname: "body" }],
	});
	const $wrap = dlg.fields_dict.body.$wrapper;

	function appendRows($grid, rows) {
		rows.forEach((row) => {
			const $row = $('<div class="ppc-group-row"></div>')
				.css({
					display: "grid",
					"grid-template-columns": "repeat(" + row.length + ",minmax(0,1fr))",
					gap: "6px",
					width: "100%",
				})
				.appendTo($grid);
			row.forEach((g) => {
				$('<button type="button" class="btn"></button>')
					.addClass(cur === g ? "btn-primary" : "btn-default")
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
						dlg.hide();
						frm.set_value("work_mode", g);
					})
					.appendTo($row);
			});
		});
	}

	function renderBody() {
		$wrap.empty();
		const $tabs = $('<div class="ppc-group-tabs" style="display:flex;gap:8px;margin-bottom:10px;flex-wrap:wrap;"></div>').appendTo($wrap);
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

		const $grid = $('<div class="ppc-group-grid" style="display:flex;flex-direction:column;gap:8px;padding:4px 0;width:100%;"></div>').appendTo($wrap);
		if (activeTab === "knitting") {
			if (PPC_KNITTING_WORK_GROUP_ROWS.length) {
				appendRows($grid, PPC_KNITTING_WORK_GROUP_ROWS);
			} else {
				$('<div class="text-muted" style="font-size:12px;padding:2px 0;"></div>')
					.text(__("织机专属组别待补充，当前展示基础组别"))
					.appendTo($grid);
				appendRows($grid, PPC_BASE_WORK_GROUP_ROWS);
			}
		} else {
			appendRows($grid, PPC_BASE_WORK_GROUP_ROWS);
			appendRows($grid, PPC_LINKING_FINISHING_EXTRA_ROWS);
		}
	}

	dlg.$wrapper.one("hidden.bs.modal", () => dlg.$wrapper.remove());
	renderBody();
	dlg.show();
}

function bindPpcWorkGroupPicker(frm) {
	const field = frm.fields_dict && frm.fields_dict.work_mode;
	if (!field || !field.$input) return;
	field.$input.attr("readonly", "readonly").attr("placeholder", __("点击选择组别")).css("cursor", "pointer");
	if (field.$input.data("ppcGroupPickerBound")) return;
	field.$input.data("ppcGroupPickerBound", 1);
	field.$input.on("click", () => {
		if (frm.doc.docstatus !== 0) return;
		openPpcWorkGroupPicker(frm);
	});
}

function getPpcPreviewKey(frm) {
	return [
		frm.doc.production_order || "",
		frm.doc.stage_process || "",
		frm.doc.work_mode || "",
		frm.doc.pricing_date || "",
		frm.doc.supplier || "",
		flt(frm.doc.planned_qty || 0),
	].join("|");
}

function showMatchedRateIntro(frm, rateApproval, rateVersion, unitPrice, currency, rateUom) {
	frm.set_intro(
		__("已匹配批准单价 {0}（版本 v{1}，单价 {2} {3}/{4}），提交后永久锁价。", [
			rateApproval,
			rateVersion || 1,
			unitPrice,
			currency || "USD",
			rateUom || "",
		]),
		"green"
	);
}

function refresh_rate_preview(frm) {
	if (frm.doc.docstatus !== 0) {
		return;
	}
	if (!frm.doc.production_order || !frm.doc.stage_process || !frm.doc.work_mode || !frm.doc.pricing_date) {
		frm.__ppc_preview_key = "";
		frm.set_intro(null);
		return;
	}

	const reqKey = getPpcPreviewKey(frm);
	frappe.call({
		method: "knitwear_piece_rate.knitwear_piece_rate.doctype.production_piece_cost.production_piece_cost.preview_piece_rate",
		args: {
			production_order: frm.doc.production_order,
			stage_process: frm.doc.stage_process,
			work_mode: frm.doc.work_mode,
			pricing_date: frm.doc.pricing_date,
			supplier: frm.doc.supplier || "",
			planned_qty: frm.doc.planned_qty || 0,
		},
		callback(r) {
			if (getPpcPreviewKey(frm) !== reqKey) return;
			const res = r.message || {};
			if (res.found) {
				frm.__ppc_preview_key = reqKey;
				frm.set_value({
					rate_approval: res.rate_approval,
					rate_version: res.rate_version,
					locked_effective_date: res.locked_effective_date,
					rate_uom: res.rate_uom,
					currency: res.currency,
					locked_unit_price: res.locked_unit_price,
					estimated_processing_fee: res.estimated_processing_fee,
				});
				showMatchedRateIntro(
					frm,
					res.rate_approval,
					res.rate_version,
					res.locked_unit_price,
					res.currency,
					res.rate_uom
				);
			} else {
				frm.__ppc_preview_key = "";
				frm.set_value({
					rate_approval: "",
					rate_version: null,
					locked_effective_date: "",
					rate_uom: "",
					currency: "USD",
					locked_unit_price: 0,
					estimated_processing_fee: 0,
				});
				if (res.message) {
					frm.set_intro(res.message, "red");
				}
			}
		},
	});
}

frappe.ui.form.on("Production Piece Cost", {
	refresh(frm) {
		bindPpcWorkGroupPicker(frm);
		if (frm.doc.docstatus === 1) {
			frm.set_intro(
				__("已锁价提交（审批单 {0} / 版本 v{1}），后续调价不影响本批次预计加工费。", [
					frm.doc.rate_approval || "",
					frm.doc.rate_version || 1,
				]),
				"green"
			);
		} else if (frm.doc.docstatus === 0) {
			const key = getPpcPreviewKey(frm);
			if (
				!frm.is_new() &&
				!frm.is_dirty() &&
				frm.doc.rate_approval &&
				flt(frm.doc.locked_unit_price) > 0
			) {
				frm.__ppc_preview_key = key;
				showMatchedRateIntro(
					frm,
					frm.doc.rate_approval,
					frm.doc.rate_version,
					frm.doc.locked_unit_price,
					frm.doc.currency,
					frm.doc.rate_uom
				);
			} else if (frm.__ppc_preview_key !== key) {
				refresh_rate_preview(frm);
			}
		}
	},

	production_order(frm) {
		refresh_rate_preview(frm);
	},

	stage_process(frm) {
		refresh_rate_preview(frm);
	},

	work_mode(frm) {
		refresh_rate_preview(frm);
	},

	supplier(frm) {
		refresh_rate_preview(frm);
	},

	pricing_date(frm) {
		refresh_rate_preview(frm);
	},

	planned_qty(frm) {
		if (frm.doc.docstatus === 0 && frm.doc.locked_unit_price > 0 && frm.doc.planned_qty > 0) {
			// Must match pieces_per_rate_unit() in domain/pricing.py: planned_qty is in pieces.
			const perUnit = frm.doc.rate_uom === "打（12件）" ? 12 : 1;
			const fee = Math.round((frm.doc.planned_qty * frm.doc.locked_unit_price / perUnit) * 100) / 100;
			frm.set_value("estimated_processing_fee", fee).then(() => {
				frm.__ppc_preview_key = getPpcPreviewKey(frm);
			});
		} else {
			refresh_rate_preview(frm);
		}
	},
});
