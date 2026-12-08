(function () {
	"use strict";

	const UI = () => window.YarnUI;

	function renderRecordPanel(frm) {
		const $wrap = frm.fields_dict.action_panel_html && frm.fields_dict.action_panel_html.$wrapper;
		if (!$wrap || frm.is_new()) return;
		UI().injectCommonStyles();

		const d = frm.doc;
		const canPutaway = Number(d.received_weight_kg || 0) > 0 && ["合格", "特采放行"].includes(d.qc_status) && !Number(d.is_closed || 0);

		let html = '<div class="yarn-panel"><div class="yarn-card">';
		html += '<div class="yarn-card-head"><div class="yarn-card-title">' + UI().escapeHtml(d.composition_summary || "") + " · " + UI().escapeHtml(d.color_name || "") + " (缸号 " + UI().escapeHtml(d.dye_lot || "-") + ")</div>";
		html += UI().statusPill(d.lifecycle_status) + "</div>";

		html += '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(135px,1fr));gap:8px;">';
		html += '<div style="padding:8px;border:1px solid #e2e8f0;border-radius:8px;background:#f8fafc;"><div style="font-size:11.5px;color:#64748b;">实收</div><div style="font-size:15px;font-weight:800;">' + Number(d.received_bags || 0) + " 包 / " + Number(d.received_weight_kg || 0).toFixed(2) + " KG</div></div>";
		html += '<div style="padding:8px;border:1px solid #e2e8f0;border-radius:8px;background:#f8fafc;"><div style="font-size:11.5px;color:#64748b;">当前库存</div><div style="font-size:15px;font-weight:800;color:#15803d;">' + Number(d.current_stock_bags || 0) + " 包 / " + Number(d.current_stock_weight_kg || 0).toFixed(2) + " KG</div></div>";
		html += '<div style="padding:8px;border:1px solid #e2e8f0;border-radius:8px;background:#f8fafc;"><div style="font-size:11.5px;color:#64748b;">质检状态</div><div style="margin-top:2px;">' + UI().statusPill(d.qc_status) + "</div></div>";
		html += '<div style="padding:8px;border:1px solid #e2e8f0;border-radius:8px;background:#f8fafc;"><div style="font-size:11.5px;color:#64748b;">缸差表 / 货位</div><div style="margin-top:2px;">' + UI().statusPill(d.shade_card_status) + " " + (d.shelf_location ? '<span class="yarn-pill blue">' + UI().escapeHtml(d.shelf_location) + "</span>" : "") + "</div></div>";
		html += "</div>";

		html += '<div class="yarn-actions">';
		if (Number(d.received_weight_kg || 0) > 0 && !Number(d.is_closed || 0)) {
			html += '<button type="button" class="btn btn-primary" id="yarn-btn-qc">去质检 (AQL 2.5 + 指标)</button>';
		}
		if (Number(d.requires_shade_card || 0) && !Number(d.is_closed || 0)) {
			html += '<button type="button" class="btn btn-default" id="yarn-btn-shade">制作 / 查看缸差表</button>';
		}
		if (canPutaway && !Number(d.is_stocked || 0)) {
			html += '<button type="button" class="btn btn-success" id="yarn-btn-putaway">点选货架入库</button>';
		}
		if (Number(d.is_stocked || 0) && !Number(d.is_closed || 0)) {
			html += '<button type="button" class="btn btn-default" id="yarn-btn-relocate">更换货架位</button>';
			if (Number(d.current_stock_weight_kg || 0) > 0) {
				html += '<button type="button" class="btn btn-primary" id="yarn-btn-issue">发起领纱出库</button>';
			}
			if (Number(d.issued_weight_kg || 0) > 0) {
				html += '<button type="button" class="btn btn-warning" id="yarn-btn-return">车间/外机退纱</button>';
			}
		}
		html += "</div></div></div>";
		$wrap.html(html);

		$wrap.find("#yarn-btn-qc").on("click", () => {
			if (d.latest_inspection && d.qc_status !== "不合格") {
				frappe.set_route("Form", "Yarn Quality Inspection", d.latest_inspection);
				return;
			}
			frappe
				.xcall("yarn_management.yarn_management.doctype.yarn_quality_inspection.yarn_quality_inspection.get_or_create_yarn_inspection", {
					yarn_record: d.name,
				})
				.then((name) => frappe.set_route("Form", "Yarn Quality Inspection", name));
		});
		$wrap.find("#yarn-btn-shade").on("click", () => {
			frappe
				.xcall("yarn_management.yarn_management.doctype.yarn_shade_lot_card.yarn_shade_lot_card.get_or_create_shade_card", {
					production_order: d.production_order,
					color_name: d.color_name,
				})
				.then((name) => frappe.set_route("Form", "Yarn Shade Lot Card", name));
		});
		$wrap.find("#yarn-btn-putaway").on("click", () => {
			UI().openShelfPickerDialog(d.shelf_location, (loc) => {
				frappe
					.xcall("yarn_management.yarn_management.doctype.yarn_record.yarn_record.putaway_yarn_records", {
						record_names: [d.name],
						shelf_location: loc,
					})
					.then(() => {
						frappe.show_alert({ message: __("已入库至货位 {0}", [loc]), indicator: "green" });
						frm.reload_doc();
					});
			});
		});
		$wrap.find("#yarn-btn-relocate").on("click", () => {
			UI().openShelfPickerDialog(d.shelf_location, (loc) => {
				frappe
					.xcall("yarn_management.yarn_management.doctype.yarn_record.yarn_record.relocate_yarn_record", {
						name: d.name,
						shelf_location: loc,
					})
					.then(() => {
						frappe.show_alert({ message: __("已调整货位至 {0}", [loc]), indicator: "green" });
						frm.reload_doc();
					});
			});
		});
		$wrap.find("#yarn-btn-issue").on("click", () => frappe.new_doc("Yarn Issue", { production_order: d.production_order }));
		$wrap.find("#yarn-btn-return").on("click", () => frappe.new_doc("Yarn Return", { production_order: d.production_order }));
	}

	frappe.ui.form.on("Yarn Record", {
		refresh(frm) { renderRecordPanel(frm); },
	});
})();
