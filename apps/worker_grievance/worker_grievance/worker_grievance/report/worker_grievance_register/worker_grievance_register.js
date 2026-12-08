frappe.query_reports["Worker Grievance Register"] = {
	filters: [
		{
			fieldname: "from_date",
			label: __("从日期"),
			fieldtype: "Date",
			default: frappe.datetime.add_months(frappe.datetime.get_today(), -12),
		},
		{
			fieldname: "to_date",
			label: __("到日期"),
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
		},
		{
			fieldname: "status",
			label: __("处理状态"),
			fieldtype: "Select",
			options: "\n待处理\n调查中\n已解决\n已关闭",
		},
		{
			fieldname: "category",
			label: __("举报类别"),
			fieldtype: "Select",
			options:
				"\n工资与福利\n工作时间与加班\n骚扰、歧视与不公平待遇\n职业健康与安全\n贪污与舞弊\n其他",
		},
	],

	onload(report) {
		report.page.add_inner_message(
			__("本报表仅包含编号、类别、状态、时间与处理人，不含举报内容、附件或查询码，可安全导出。")
		);
	},
};
