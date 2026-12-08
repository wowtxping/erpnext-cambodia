(function () {
	"use strict";

	frappe.listview_settings["Accessory Record"] = {
		add_fields: [
			"production_order",
			"style_no",
			"customer",
			"accessory_type",
			"receipt_date",
			"received_qty",
			"current_stock_qty",
			"qc_status",
			"trim_card_status",
			"shelf_location",
			"lifecycle_status",
			"is_closed",
		],
		get_indicator(doc) {
			const s = doc.lifecycle_status || "待质检";
			if (["在库", "已退回结案"].includes(s)) return [s, "green", "lifecycle_status,=," + s];
			if (["部分出库", "已出库", "待入库"].includes(s)) return [s, "blue", "lifecycle_status,=," + s];
			if (["待质检", "质检中", "待制卡"].includes(s)) return [s, "orange", "lifecycle_status,=," + s];
			return [s, "gray", "lifecycle_status,=," + s];
		},
		onload(listview) {
			if (listview.__acc_qf_bound) return;
			listview.__acc_qf_bound = true;

			const chips = [
				{ label: "全部", filters: [] },
				{ label: "生产中", filters: [["Accessory Record", "is_closed", "=", 0]] },
				{ label: "待质检", filters: [["Accessory Record", "lifecycle_status", "=", "待质检"]] },
				{ label: "待制卡", filters: [["Accessory Record", "lifecycle_status", "=", "待制卡"]] },
				{ label: "待入库", filters: [["Accessory Record", "lifecycle_status", "=", "待入库"]] },
				{ label: "在库", filters: [["Accessory Record", "lifecycle_status", "=", "在库"]] },
				{ label: "已出库", filters: [["Accessory Record", "lifecycle_status", "in", ["部分出库", "已出库"]]] },
				{ label: "已退回结案", filters: [["Accessory Record", "lifecycle_status", "=", "已退回结案"]] },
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
			if (listview.$frappe_list) {
				$bar.prependTo(listview.$frappe_list);
			}
		},
	};
})();
