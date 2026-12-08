(() => {
	"use strict";
	frappe.provide("frappe.qc_meeting");
	frappe.qc_meeting.method = "knitwear_qc.qc_dashboards.doctype.quality_meeting.quality_meeting";

	frappe.qc_meeting.open_start = function (onCreate = (details) => {
		return frappe.new_doc("Quality Meeting", {}, (doc) => Object.assign(doc, details));
	}) {
		const dialog = new frappe.ui.Dialog({
			title: __("添加会议"),
			size: "large",
			fields: [{fieldtype: "HTML", fieldname: "body"}],
		});
		const $body = dialog.fields_dict.body.$wrapper;
		$('<input class="form-control qc-po-search" type="search">')
			.attr({placeholder: __("搜索款号或生产单号"), "aria-label": __("搜索款号或生产单号")})
			.appendTo($body);
		$('<div class="qc-po-results"></div>').appendTo($body);
		const $types = $('<div class="qc-meeting-types"></div>').appendTo($body);
		let selection = 0;
		dialog.$wrapper.one("hidden.bs.modal", () => {
			selection++;
			dialog.$wrapper.remove();
		});

		frappe.qc.bind_production_order_picker(dialog, async (order) => {
			const request = ++selection;
			$types.text(__("正在读取生产单…"));
			try {
				const {meeting_types, ...details} = await frappe.xcall(frappe.qc_meeting.method + ".draft_details", {
					production_order: order.name,
				});
				if (request !== selection) return;
				$types.empty().append($("<strong></strong>").text(__("选择会议类型")));
				const $choices = $('<div class="qc-meeting-type-options"></div>').appendTo($types);
				for (const type of meeting_types) {
					$('<button type="button" class="btn btn-primary"></button>').text(__(type)).on("click", () => {
						dialog.hide();
						onCreate({...details, meeting_type: type});
					}).appendTo($choices);
				}
			} catch {
				if (request === selection) $types.text(__("读取生产单失败，请重试"));
			}
		}, () => { selection++; $types.empty(); });
		dialog.show();
	};
})();
