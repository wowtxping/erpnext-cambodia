"""18 类 QC 巡检报告（fixtures 里的 DocType）按生产单查询时加索引。

fixtures/customisations.json 里这些 DocType 的 production_order 已标 search_index，
导入 fixtures 时 Frappe 会建索引；这里在 migrate 时再补一次，避免没导入 fixtures 的站点缺索引。
这一列已经有索引（不管叫什么名字）就跳过，不重复建。
"""

import frappe

from knitwear_qc.qc_report_signature import REPORT_DOCTYPES

INDEXED = ("production_order",)


def execute():
	for doctype in REPORT_DOCTYPES:
		if not frappe.db.table_exists(doctype):
			continue
		for field in INDEXED:
			if frappe.db.has_column(doctype, field) and not _has_index_on(doctype, field):
				frappe.db.add_index(doctype, [field])


def _has_index_on(doctype, field):
	return bool(
		frappe.db.sql(
			"SHOW INDEX FROM `tab{0}` WHERE Column_name = %s AND Seq_in_index = 1".format(doctype),
			(field,),
		)
	)
