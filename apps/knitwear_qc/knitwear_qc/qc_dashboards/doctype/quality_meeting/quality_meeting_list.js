frappe.listview_settings["Quality Meeting"] = {
	onload(listview) {
		listview.make_new_doc = () => frappe.qc_meeting.open_start();
		const $links = $('<div class="qc-meeting-list-links"></div>').prependTo(listview.$frappe_list);
		$('<button type="button" class="btn btn-default btn-sm"></button>')
			.text(__("历史会议记录"))
			.on("click", () => frappe.set_route("query-report", "会议记录 Meeting Minutes"))
			.appendTo($links);
	},
	refresh(listview) {
		if (frappe.model.can_create("Quality Meeting")) {
			listview.page.set_primary_action(__("添加会议"), () => frappe.qc_meeting.open_start(), "add");
		}
	},
};
