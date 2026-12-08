(() => {
	"use strict";
	frappe.provide("frappe.qc");

	frappe.qc.bind_production_order_picker = function (dialog, onSelect, onSearch = () => {}) {
		const $body = dialog.fields_dict.body.$wrapper;
		const $input = $body.find(".qc-po-search");
		const $results = $body.find(".qc-po-results");
		let timer;
		let generation = 0;

		dialog.$wrapper.one("hide.bs.modal", () => {
			clearTimeout(timer);
			generation++;
		});
		$results.on("click", ".qc-po-row", function () {
			$results.find(".qc-po-row").removeClass("active").attr("aria-pressed", "false").css("background", "");
			$(this).addClass("active").attr("aria-pressed", "true").css("background", "#eef4ff");
			onSelect($(this).data("order"));
		});
		$input.on("input", function () {
			const query = this.value.trim();
			const request = ++generation;
			clearTimeout(timer);
			$results.empty();
			onSearch();
			if (!query) return;

			timer = setTimeout(async () => {
				try {
					const rows = await frappe.xcall("frappe.client.get_list", {
						doctype: "Production Order",
						fields: ["name", "style_no", "qty"],
						or_filters: [["style_no", "like", "%" + query + "%"], ["name", "like", "%" + query + "%"]],
						limit_page_length: 20,
						order_by: "modified desc",
					});
					if (request !== generation) return;
					if (!rows.length) {
						$results.text(__("没有匹配的生产单"));
						return;
					}
					for (const order of rows) {
						const $row = $('<button type="button" class="qc-po-row" aria-pressed="false"></button>')
							.css({display: "block", width: "100%", textAlign: "start", padding: "10px 12px",
								border: "0", borderBottom: "1px solid var(--border-color)", background: ""})
							.data("order", order).appendTo($results);
						$("<strong></strong>").text(order.style_no || order.name).appendTo($row);
						$('<div class="text-muted small"></div>').text(order.name + " · " + (order.qty || 0) + " " + __("件")).appendTo($row);
					}
				} catch {
					if (request === generation) $results.text(__("搜索失败，请重试"));
				}
			}, 300);
		});
		dialog.$wrapper.one("shown.bs.modal", () => $input.trigger("focus"));
	};
})();
