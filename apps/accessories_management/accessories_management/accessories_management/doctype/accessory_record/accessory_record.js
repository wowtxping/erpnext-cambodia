(function () {
	"use strict";

	const UI = () => window.AccessoriesUI;

	function renderRecordPanel(frm) {
		const $wrap = frm.fields_dict.action_panel_html && frm.fields_dict.action_panel_html.$wrapper;
		if (!$wrap || frm.is_new()) return;
		UI().injectCommonStyles();

		const d = frm.doc;
		const canPutaway =
			Number(d.received_qty || 0) > 0 &&
			["合格", "特采放行"].includes(d.qc_status) &&
			d.trim_card_status === "已确认" &&
			!Number(d.is_closed || 0);

		let html = '<div class="acc-panel"><div class="acc-card">';
		html += '<div class="acc-card-head"><div class="acc-card-title">' + UI().escapeHtml(d.accessory_type || "") + " · " + UI().escapeHtml(d.style_no || d.production_order) + "</div>";
		html += UI().statusPill(d.lifecycle_status) + "</div>";

		html += '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:8px;">';
		html += '<div style="padding:8px;border:1px solid #e2e8f0;border-radius:8px;background:#f8fafc;"><div style="font-size:11.5px;color:#64748b;">实收 / 单据</div><div style="font-size:16px;font-weight:800;">' + Number(d.received_qty || 0) + " / " + Number(d.doc_qty || 0) + " " + UI().escapeHtml(d.uom || "") + "</div></div>";
		html += '<div style="padding:8px;border:1px solid #e2e8f0;border-radius:8px;background:#f8fafc;"><div style="font-size:11.5px;color:#64748b;">当前库存</div><div style="font-size:16px;font-weight:800;color:#15803d;">' + Number(d.current_stock_qty || 0) + " " + UI().escapeHtml(d.uom || "") + "</div></div>";
		html += '<div style="padding:8px;border:1px solid #e2e8f0;border-radius:8px;background:#f8fafc;"><div style="font-size:11.5px;color:#64748b;">质检状态</div><div style="margin-top:2px;">' + UI().statusPill(d.qc_status) + "</div></div>";
		html += '<div style="padding:8px;border:1px solid #e2e8f0;border-radius:8px;background:#f8fafc;"><div style="font-size:11.5px;color:#64748b;">辅料卡 / 货位</div><div style="margin-top:2px;">' + UI().statusPill(d.trim_card_status) + " " + (d.shelf_location ? '<span class="acc-pill blue">' + UI().escapeHtml(d.shelf_location) + "</span>" : "") + "</div></div>";
		html += "</div>";

		html += '<div class="acc-actions">';
		if (Number(d.received_qty || 0) > 0 && !Number(d.is_closed || 0)) {
			html += '<button type="button" class="btn btn-primary" id="acc-btn-qc">去质检 (AQL 2.5)</button>';
			html += '<button type="button" class="btn btn-default" id="acc-btn-card">辅料卡拍照确认</button>';
		}
		if (canPutaway && !Number(d.is_stocked || 0)) {
			html += '<button type="button" class="btn btn-success" id="acc-btn-putaway">点选货架入库</button>';
		}
		if (Number(d.is_stocked || 0) && !Number(d.is_closed || 0)) {
			html += '<button type="button" class="btn btn-default" id="acc-btn-relocate">更换货架位</button>';
			if (Number(d.current_stock_qty || 0) > 0) {
				html += '<button type="button" class="btn btn-primary" id="acc-btn-issue">发起领料出库</button>';
			}
			if (Number(d.issued_qty || 0) > 0) {
				html += '<button type="button" class="btn btn-warning" id="acc-btn-return">车间余料退回</button>';
			}
		}
		html += "</div></div></div>";
		$wrap.html(html);

		$wrap.find("#acc-btn-qc").on("click", () => {
			if (d.latest_inspection) {
				frappe.set_route("Form", "Accessory Quality Inspection", d.latest_inspection);
				return;
			}
			frappe
				.xcall("accessories_management.accessories_management.doctype.accessory_quality_inspection.accessory_quality_inspection.get_or_create_inspection", {
					accessory_record: d.name,
				})
				.then((name) => frappe.set_route("Form", "Accessory Quality Inspection", name));
		});
		$wrap.find("#acc-btn-card").on("click", () => {
			frappe
				.xcall("accessories_management.accessories_management.doctype.accessory_trim_card.accessory_trim_card.get_or_create_trim_card", {
					production_order: d.production_order,
				})
				.then((name) => frappe.set_route("Form", "Accessory Trim Card", name));
		});
		$wrap.find("#acc-btn-putaway").on("click", () => {
			UI().openShelfPickerDialog(d.shelf_location, (loc) => {
				frappe
					.xcall("accessories_management.accessories_management.doctype.accessory_record.accessory_record.putaway_records", {
						record_names: [d.name],
						shelf_location: loc,
					})
					.then(() => {
						frappe.show_alert({ message: __("已入库至货位 {0}", [loc]), indicator: "green" });
						frm.reload_doc();
					});
			});
		});
		$wrap.find("#acc-btn-relocate").on("click", () => {
			UI().openShelfPickerDialog(d.shelf_location, (loc) => {
				frappe
					.xcall("accessories_management.accessories_management.doctype.accessory_record.accessory_record.relocate_record", {
						name: d.name,
						shelf_location: loc,
					})
					.then(() => {
						frappe.show_alert({ message: __("已调整货位至 {0}", [loc]), indicator: "green" });
						frm.reload_doc();
					});
			});
		});
		$wrap.find("#acc-btn-issue").on("click", () => {
			frappe.new_doc("Accessory Issue", { production_order: d.production_order });
		});
		$wrap.find("#acc-btn-return").on("click", () => {
			frappe.new_doc("Accessory Return", { production_order: d.production_order });
		});
	}

	frappe.ui.form.on("Accessory Record", {
		refresh(frm) {
			renderRecordPanel(frm);
		},
	});
})();
