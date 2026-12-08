"""质检单 / QC 报告的「质检分组」字段 qc_group：QA组 或 生产组。

质量主页把单据分成「QA质检单」「生产质检单」两类（Page qc-forms），以前只是按单据类型
在代码里分，单据本身没有分组属性。现在每张单据都存一个 qc_group：
- 质检单 Quality Inspection：检验阶段是 首件 / 中期 / 预尾期 / 尾期 → QA组，其它阶段 → 生产组；
- 织机 / 缝盘 / 车缝巡检QC报告、特殊工序抽查报告 → QA组；
- 其余所有 QC 报告 → 生产组（没有 QA组 属性的一律算生产组）。

字段只读，保存时（validate）按上面的规则自动填；历史单据由补丁
knitwear_qc.patches.backfill_qc_group 补上。QA 的阶段 / 报告类型必须和
qc_form_list.QA_TYPES 一致（test_qc_group 校验）。

hooks.py 加载时会导入本模块，所以 frappe 只在函数内导入。
"""

from knitwear_qc.qc_report_signature import REPORT_DOCTYPES

FIELDNAME = "qc_group"
LABEL = "质检分组 QC Group"
QA = "QA组 QA Group"
PRODUCTION = "生产组 Production Group"
OPTIONS = QA + "\n" + PRODUCTION

QI = "Quality Inspection"
SPECIAL_PROCESS_DOCTYPES = ("QC Special Process Spot Check", "QC Special Process Full Inspection")
# 所有带 qc_group 的单据：质检单 + 18 类巡检报告（fixtures）+ 特殊工序抽查 / 全检（app DocType）
DOCTYPES = (QI,) + tuple(REPORT_DOCTYPES) + SPECIAL_PROCESS_DOCTYPES

QA_STAGES = frozenset({"首件 Initial", "中期 In-line", "预尾期 Prefinal", "尾期 Final"})
QA_REPORT_DOCTYPES = frozenset(
	{
		"QC Knitting Patrol Report",
		"QC Linking Patrol Report",
		"QC Label Patrol Report",
		"QC Special Process Spot Check",
	}
)


def group_for(doctype, inspection_stage=None):
	"""QA / PRODUCTION for a form of this doctype (and QI inspection stage)."""
	if doctype == QI:
		return QA if inspection_stage in QA_STAGES else PRODUCTION
	return QA if doctype in QA_REPORT_DOCTYPES else PRODUCTION


def set_qc_group(doc, method=None):
	"""validate：按单据类型 / 检验阶段填 qc_group。"""
	if doc.meta.has_field(FIELDNAME):
		doc.set(FIELDNAME, group_for(doc.doctype, doc.get("inspection_stage")))


def field_def(insert_after=None):
	df = {
		"fieldname": FIELDNAME,
		"fieldtype": "Select",
		"label": LABEL,
		"options": OPTIONS,
		"default": PRODUCTION,
		"read_only": 1,
		"in_list_view": 0,
		"in_standard_filter": 1,
		"search_index": 1,
		"no_copy": 0,
	}
	if insert_after:
		df["insert_after"] = insert_after
	return df
