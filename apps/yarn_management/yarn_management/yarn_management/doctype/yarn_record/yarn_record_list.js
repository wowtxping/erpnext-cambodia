(function () {
	"use strict";

	frappe.listview_settings["Yarn Record"] = {
		add_fields: [
			"production_order",
			"style_no",
			"customer",
			"composition_summary",
			"dye_lot",
			"yarn_count",
			"receipt_date",
			"current_stock_bags",
			"current_stock_weight_kg",
			"qc_status",
			"shelf_location",
			"lifecycle_status",
			"is_closed",
		],
		get_indicator(doc) {
			const s = doc.lifecycle_status || "待质检";
			if (["在库", "已退回结案"].includes(s)) return [s, "green", "lifecycle_status,=," + s];
			if (["部分出库", "已出库", "待入库"].includes(s)) return [s, "blue", "lifecycle_status,=," + s];
			if (["待质检", "质检中"].includes(s)) return [s, "orange", "lifecycle_status,=," + s];
			return [s, "gray", "lifecycle_status,=," + s];
		},
		onload(listview) {
			if (listview.__yarn_qf_bound) return;
			listview.__yarn_qf_bound = true;
			const chips = [
				{ label: "全部", filters: [] },
				{ label: "生产中", filters: [["Yarn Record", "is_closed", "=", 0]] },
				{ label: "待质检", filters: [["Yarn Record", "lifecycle_status", "=", "待质检"]] },
				{ label: "待入库", filters: [["Yarn Record", "lifecycle_status", "=", "待入库"]] },
				{ label: "在库", filters: [["Yarn Record", "lifecycle_status", "=", "在库"]] },
				{ label: "已出库", filters: [["Yarn Record", "lifecycle_status", "in", ["部分出库", "已出库"]]] },
				{ label: "已退回结案", filters: [["Yarn Record", "lifecycle_status", "=", "已退回结案"]] },
			];
			const $bar = $('<div style="display:flex;flex-wrap:wrap;gap:6px;padding:8px 12px;border-bottom:1px solid #e2e8f0;background:#fff;"></div>');
			chips.forEach((c) => {
				$('<button type="button" class="btn btn-xs btn-default"></button>')
					.text(c.label)
					.on("click", () => {
						if (!listview.filter_area) return;
						listview.filter_area.clear(false).then(() => {
							if (c.filters.length) return listview.filter_area.add(c.filters, false);
						}).then(() => listview.refresh());
					})
					.appendTo($bar);
			});
			if (listview.$frappe_list) $bar.prependTo(listview.$frappe_list);
		},
	};
})();
