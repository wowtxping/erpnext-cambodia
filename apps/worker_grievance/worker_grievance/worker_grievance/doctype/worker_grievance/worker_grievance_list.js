frappe.listview_settings["Worker Grievance"] = {
	add_fields: ["status", "category", "received_on", "handler", "evidence_count"],
	get_indicator(doc) {
		const colors = {
			待处理: "orange",
			调查中: "blue",
			已解决: "green",
			已关闭: "gray",
		};
		return [__(doc.status), colors[doc.status] || "gray", `status,=,${doc.status}`];
	},
	onload(listview) {
		listview.page.add_inner_button(__("只看待处理"), () => {
			listview.filter_area.clear();
			listview.filter_area.add([["Worker Grievance", "status", "=", "待处理"]]);
		});
		listview.page.add_inner_button(__("处理看板"), () => {
			frappe.set_route("worker-grievance-dashboard");
		});
	},
};
