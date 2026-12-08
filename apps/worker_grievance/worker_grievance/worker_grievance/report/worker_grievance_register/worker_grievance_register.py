"""Desensitized grievance register.

The report intentionally contains no report content, no attachments, no query
hash and no reporter data. It is safe to export to Excel/CSV for audit review.
"""

from __future__ import annotations

import datetime

import frappe
from frappe import _


def execute(filters=None):
	filters = filters or {}
	frappe.has_permission("Worker Grievance", "report", throw=True)

	conditions = ["1=1"]
	values: list = []
	if filters.get("from_date"):
		conditions.append("g.received_on >= %s")
		values.append(datetime.datetime.combine(frappe.utils.getdate(filters["from_date"]), datetime.time.min))
	if filters.get("to_date"):
		conditions.append("g.received_on < %s")
		values.append(
			datetime.datetime.combine(
				frappe.utils.add_days(frappe.utils.getdate(filters["to_date"]), 1), datetime.time.min
			)
		)
	if filters.get("status"):
		conditions.append("g.status = %s")
		values.append(filters["status"])
	if filters.get("category"):
		conditions.append("g.category = %s")
		values.append(filters["category"])

	rows = frappe.db.sql(
		f"""
		select
			g.name as grievance,
			g.category,
			g.status,
			g.received_on,
			g.first_response_on,
			g.closed_on,
			case when g.closed_on is not null
				then datediff(g.closed_on, date(g.received_on)) end as days_to_close,
			g.message_count as message_count,
			g.handler
		from `tabWorker Grievance` g
		where {" and ".join(conditions)}
		order by g.received_on desc
		""",
		values,
		as_dict=True,
	)

	columns = [
		{"label": _("举报编号"), "fieldname": "grievance", "fieldtype": "Link", "options": "Worker Grievance", "width": 150},
		{"label": _("举报类别"), "fieldname": "category", "fieldtype": "Data", "width": 200},
		{"label": _("处理状态"), "fieldname": "status", "fieldtype": "Data", "width": 100},
		{"label": _("接收时间"), "fieldname": "received_on", "fieldtype": "Datetime", "width": 160},
		{"label": _("首次回复时间"), "fieldname": "first_response_on", "fieldtype": "Datetime", "width": 160},
		{"label": _("结案日期"), "fieldname": "closed_on", "fieldtype": "Date", "width": 110},
		{"label": _("处理天数"), "fieldname": "days_to_close", "fieldtype": "Int", "width": 90},
		{"label": _("消息数"), "fieldname": "message_count", "fieldtype": "Int", "width": 80},
		{"label": _("处理负责人"), "fieldname": "handler", "fieldtype": "Link", "options": "User", "width": 180},
	]
	return columns, rows
