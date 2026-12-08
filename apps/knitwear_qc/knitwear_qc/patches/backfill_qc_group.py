"""给所有质检单 / QC 报告加「质检分组」qc_group，并补历史单据。

- 质检单 Quality Inspection：加自定义字段（检验阶段后面）；
- 18 类巡检报告（fixtures 里的自定义 DocType）：直接在 DocType 里加字段（日期后面），
  和 fixtures/customisations.json 一致，这样只跑 migrate 也能用，不用先导入 fixtures；
- 特殊工序抽查 / 全检：app DocType JSON 自带，migrate 同步。
历史单据：QA 阶段 / QA 报告 → QA组，其余全部 → 生产组。不改 modified。
可重复运行。
"""

import frappe

from knitwear_qc.qc_group import (
	DOCTYPES,
	FIELDNAME,
	PRODUCTION,
	QA,
	QA_REPORT_DOCTYPES,
	QA_STAGES,
	QI,
	field_def,
)

QI_INSERT_AFTER = "record_type"
REPORT_INSERT_AFTER = "report_date"


def _ensure_qi_field():
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	if frappe.get_meta(QI).has_field(FIELDNAME):
		return
	create_custom_fields({QI: [field_def(QI_INSERT_AFTER)]}, update=True)


def _ensure_doctype_field(doctype):
	doc = frappe.get_doc("DocType", doctype)
	if any(f.fieldname == FIELDNAME for f in doc.fields):
		return
	df = field_def()
	row = doc.append("fields", df)
	doc.fields.remove(row)
	pos = next((i + 1 for i, f in enumerate(doc.fields) if f.fieldname == REPORT_INSERT_AFTER), 0)
	doc.fields.insert(pos, row)
	for i, f in enumerate(doc.fields, start=1):
		f.idx = i
	doc.save(ignore_permissions=True)


def ensure_fields():
	for doctype in DOCTYPES:
		if not frappe.db.exists("DocType", doctype):
			continue
		if doctype == QI:
			_ensure_qi_field()
		elif frappe.db.get_value("DocType", doctype, "custom"):
			_ensure_doctype_field(doctype)
		# app DocType（特殊工序）由 JSON 同步


def backfill():
	for doctype in DOCTYPES:
		if not frappe.db.exists("DocType", doctype):
			continue
		if not frappe.db.has_column(doctype, FIELDNAME):
			continue
		table = f"`tab{doctype}`"
		if doctype == QI:
			stages = tuple(sorted(QA_STAGES))
			frappe.db.sql(
				f"update {table} set `{FIELDNAME}` = if(`inspection_stage` in %(stages)s, %(qa)s, %(prod)s)",
				{"stages": stages, "qa": QA, "prod": PRODUCTION},
			)
		else:
			value = QA if doctype in QA_REPORT_DOCTYPES else PRODUCTION
			frappe.db.sql(f"update {table} set `{FIELDNAME}` = %s", (value,))


def execute():
	ensure_fields()
	frappe.clear_cache()
	backfill()
