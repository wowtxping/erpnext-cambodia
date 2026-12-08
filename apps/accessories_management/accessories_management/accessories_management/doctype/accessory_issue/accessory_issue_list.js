frappe.listview_settings["Accessory Issue"] = {
	add_fields: ["issue_status"],
	get_indicator(doc) {
		const map = { 草稿: "gray", 在途: "blue", 已签收: "green", 已取消: "red" };
		const s = doc.issue_status || "草稿";
		return [__(s), map[s] || "gray", "issue_status,=," + s];
	},
};
