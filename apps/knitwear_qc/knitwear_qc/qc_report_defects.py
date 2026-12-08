"""QC 巡检报告的疵点选择器数据（添加疵品 / 添加疵点）。

各报告角色（QC织机巡检、QC总查……）不一定有 `QC Defect` 的读取权限，
所以选择器通过这个接口取疵点清单：只要能读当前报告就能取。
"""

import frappe

from knitwear_qc.qc_group import QI
from knitwear_qc.qc_report_signature import REPORT_DOCTYPES
from knitwear_qc.special_process import DOCTYPES as SPECIAL_PROCESS_DOCTYPES

DEFECT_FIELDS = ["name", "defect_name_zh", "defect_name_en", "defect_name_kh", "category", "process"]


@frappe.whitelist()
def get_defect_options(doctype):
	if doctype not in (QI, *REPORT_DOCTYPES, *SPECIAL_PROCESS_DOCTYPES):
		frappe.throw("不支持的报告类型 / Unsupported report type")
	if not frappe.has_permission(doctype, "read"):
		frappe.throw("没有权限 / Not permitted", frappe.PermissionError)
	meta = frappe.get_meta("QC Defect")
	fields = [f for f in DEFECT_FIELDS if f == "name" or meta.has_field(f)]
	order_by = "priority desc, name asc" if meta.has_field("priority") else "name asc"
	return frappe.get_all("QC Defect", fields=fields, order_by=order_by, limit_page_length=1000)
