"""QA质检单 / 生产质检单 合并列表（Page qc-forms）。

质量主页的「QA质检单」「生产质检单」按钮打开 /desk/qc-forms/qa 或 /desk/qc-forms/production，
把多种 QC 单据混在一个列表里：质检单（Quality Inspection）按检验阶段拆成几种类型，
其余每种巡检报告 DocType 是一种类型。每种类型用 frappe.get_list 查（遵守权限），
再按日期合并排序、分页。
"""

from __future__ import annotations

import json
from datetime import timedelta

import frappe
from frappe import _
from frappe.utils import cint, getdate, today

from knitwear_qc.qc_group import FIELDNAME as QC_GROUP_FIELD
from knitwear_qc.qc_group import QA as QC_GROUP_QA

ALLOWED_ROLES = ("System Manager", "Quality Manager", "Quality Supervisor", "QC Inspector")
QI = "Quality Inspection"

# (key, zh, en, doctype, inspection_stage or None)
QA_TYPES: tuple[tuple[str, str, str, str, str | None], ...] = (
	("initial", "首件", "First Piece", QI, "首件 Initial"),
	("inline", "中期", "In-line", QI, "中期 In-line"),
	("prefinal", "预尾期", "Pre-Final", QI, "预尾期 Prefinal"),
	("final", "尾期", "Final", QI, "尾期 Final"),
	("knitting_patrol", "织机巡检QC报告", "Knitting Patrol QC", "QC Knitting Patrol Report", None),
	("linking_patrol", "缝盘巡检QC报告", "Linking Patrol QC", "QC Linking Patrol Report", None),
	("label_patrol", "车缝巡检QC报告", "Sewing Patrol QC", "QC Label Patrol Report", None),
	("special_spot", "特殊工序抽查报告", "Special Process Spot Check", "QC Special Process Spot Check", None),
)

PRODUCTION_TYPES: tuple[tuple[str, str, str, str, str | None], ...] = (
	("knitting", "织机", "Knitting", QI, "织机 Knitting"),
	("linking", "缝盘", "Linking", QI, "缝盘 Linking"),
	("finishing", "后整", "Finishing", QI, "后整 Finishing"),
	("panel", "查片报告", "Panel Inspection", QI, "查片报告 Panel Checking"),
	("seam", "查缝报告", "Seam Inspection", "QC Seam Inspection Report", None),
	("linking_light", "挑撞照灯报告", "Trimming Light Check", "QC Linking Light Inspection", None),
	("wash_sheet", "洗水工艺单", "Wash Process Sheet", "QC Wash Process Sheet", None),
	("washing_patrol", "洗水抽查报告", "Washing Spot Check", "QC Washing Patrol Report", None),
	("button_pull", "纽扣拉力测试记录", "Button Pull Test", "QC Button Pull Test Record", None),
	("prefinal_qc", "前查QC报告", "Pre-Final QC", "QC Pre-Final Inspection", None),
	("prefinal_light", "前查照灯报告", "Pre-Final Light Check", "QC Pre-Final Light Inspection", None),
	("pressing", "烫衣度尺报告", "Pressing Measurement", "QC Pressing Measurement Report", None),
	("recheck", "复查QC报告", "Recheck QC", "QC Recheck Report", None),
	("final_qc", "总查QC报告", "Final QC", "QC Final Inspection", None),
	("packing_tag", "包装挂牌抽查报告", "Packing Tag Audit", "QC Packing Tag Audit", None),
	("nine_point", "九点测试报告", "Nine-Point Test", "QC Nine-Point Test Report", None),
	("needle", "检针报告", "Needle Detection", "QC Needle Detection Report", None),
	("moisture", "服装湿度检测报告", "Garment Moisture Test", "QC Garment Moisture Test Report", None),
	("special_full", "特殊工序全检报告", "Special Process Full Inspection", "QC Special Process Full Inspection", None),
)

GROUPS = {"qa": QA_TYPES, "production": PRODUCTION_TYPES}

# 一个类型按钮可以查多种单据：查片报告既有质检单「查片报告 Panel Checking」阶段，
# 也有单独的巡检报告 DocType QC Panel Inspection Report（QC-CP-，现场实际提交的大多是它）。
# 以前「查片报告」按钮只查质检单阶段，提交的 QC-CP 报告在生产质检单里一张都看不到。
EXTRA_SOURCES: dict[str, tuple[tuple[str, str | None], ...]] = {
	"panel": (("QC Panel Inspection Report", None),),
}


def _sources(key, doctype, stage):
	"""该类型要查的 (doctype, inspection_stage) 列表。"""
	return ((doctype, stage),) + EXTRA_SOURCES.get(key, ())


def _new_doctype(key, doctype, stage):
	"""只选这一个类型时页面「新建」按钮建哪种单据：第一种巡检报告 DocType；纯质检单类型走「开始验货」，返回空。"""
	return next((dt for dt, _st in _sources(key, doctype, stage) if dt != QI), "")


def _qc_group_filter(doctype, group):
	"""按单据自己的「质检分组」qc_group 过滤：QA 列表只要 QA组，生产列表是其余（含空值）。

	字段还没迁移的站点（没跑 migrate）不加过滤，仍按单据类型分。
	"""
	if group not in GROUPS or not frappe.get_meta(doctype).has_field(QC_GROUP_FIELD):
		return None
	if group == "qa":
		return [doctype, QC_GROUP_FIELD, "=", QC_GROUP_QA]
	return [doctype, QC_GROUP_FIELD, "!=", QC_GROUP_QA]
STATUSES = ("draft", "unsigned", "signed")
MAX_PAGE = 100


def _guard():
	if frappe.session.user == "Guest":
		frappe.throw(_("登录后才能查看 / Please log in"), frappe.PermissionError)
	if not set(ALLOWED_ROLES) & set(frappe.get_roles(frappe.session.user)):
		frappe.throw(_("没有质量数据权限 / Not permitted"), frappe.PermissionError)


def _date_range(period, from_date=None, to_date=None):
	day = getdate(today())
	if period == "today":
		return day, day
	if period == "week":
		return day - timedelta(days=day.weekday()), day
	if period == "month":
		return day.replace(day=1), day
	if period == "custom" and (from_date or to_date):
		start = getdate(from_date) if from_date else None
		end = getdate(to_date) if to_date else None
		if start and end and start > end:
			start, end = end, start
		return start, end
	return None, None


def _parse_list(value):
	if not value:
		return []
	if isinstance(value, str):
		try:
			value = json.loads(value)
		except ValueError:
			value = [v for v in value.split(",") if v]
	return [str(v) for v in value if v]


def _verdict(value):
	"""'接受 Accept' -> '接受'; QI report_status already plain Chinese."""
	return (value or "").split(" ")[0]


# 有组别字段 workshop 的单据；其余巡检报告没有组别（test_qc_form_list 核对 DocType JSON / fixtures）
WORKSHOP_DOCTYPES = frozenset({QI, "QC Special Process Spot Check", "QC Special Process Full Inspection"})

VERDICTS = ("接受", "不接受", "待复", "担保", "待检")
# 巡检报告的 verdict 选项（质检单 report_status 直接是中文）；担保 / 待检 只有质检单有。
REPORT_VERDICTS = {"接受": "接受 Accept", "不接受": "不接受 Reject", "待复": "待复 Recheck"}


def _user_label(user, cache):
	if not user:
		return ""
	if user not in cache:
		cache[user] = frappe.db.get_value("User", user, "full_name") or user
	return cache[user]


# 验货QC：列表显示、筛选选项、筛选查询用同一套规则（_person）。
# - 质检单：「查货QC」(qc_inspector, Data, 存的是姓名) 有值就用它，没有才用创建人；
# - 巡检报告：QC签名人 (qc_signed_by, User) 有值就用它，没有才用创建人。
# 筛选键：账号用 "user:<用户ID>"（停用账号也算，同名账号能区分）；质检单只存姓名的用
# "name:<原值>" 原样匹配，不去猜它属于哪个同名账号。姓名只做显示。
USER_KEY = "user:"
NAME_KEY = "name:"


def _person(doctype, doc, cache):
	"""(filter key, display label) of the QC who did this form; ("", "") when unknown."""
	if doctype == QI:
		text = doc.get("qc_inspector") or ""
		if text:
			return NAME_KEY + text, text.strip() or text
		user = doc.get("owner")
	else:
		user = doc.get("qc_signed_by") or doc.get("owner")
	if not user:
		return "", ""
	return USER_KEY + user, _user_label(user, cache)


def _parse_inspector(value):
	"""'user:<id>' / 'name:<text>' → (kind, value). A bare value (old clients) is a 查货QC name."""
	value = value or ""
	for kind, prefix in (("user", USER_KEY), ("name", NAME_KEY)):
		if value.startswith(prefix) and value[len(prefix) :]:
			return kind, value[len(prefix) :]
	return "name", value


def _option_labels(keys_labels):
	"""Display names for the 验货QC options; same-name accounts get their user ID appended."""
	by_label = {}
	for key, label in keys_labels.items():
		by_label.setdefault(label, []).append(key)
	out = {}
	for label, keys in by_label.items():
		for key in keys:
			if len(keys) > 1 and key.startswith(USER_KEY):
				out[key] = f"{label} · {key[len(USER_KEY):]}"
			else:
				out[key] = label
	return out


def _filters_for(
	doctype, stage, start, end, status, search, verdict=None, work_group=None, inspector=None, group=None
):
	"""Return (filters, or_filters), or None when this doctype can never match the filters."""
	is_qi = doctype == QI
	if work_group and doctype not in WORKSHOP_DOCTYPES:
		return None  # 这类巡检报告没有组别字段
	if verdict and not is_qi and verdict not in REPORT_VERDICTS:
		return None
	filters = [[doctype, "docstatus", "<", 2]]
	or_filters = None
	group_filter = _qc_group_filter(doctype, group)
	if group_filter:
		filters.append(group_filter)
	if stage:
		filters.append([doctype, "inspection_stage", "=", stage])
	if start:
		filters.append([doctype, "report_date", ">=", start])
	if end:
		filters.append([doctype, "report_date", "<=", end])
	if status == "draft":
		filters.append([doctype, "docstatus", "=", 0])
	elif status == "unsigned":
		filters.append([doctype, "docstatus", "=", 1])
		filters.append([doctype, "supervisor_signature", "is", "not set"])
	elif status == "signed":
		filters.append([doctype, "supervisor_signature", "is", "set"])
	if verdict:
		filters.append([doctype, "report_status", "=", verdict] if is_qi else [doctype, "verdict", "=", REPORT_VERDICTS[verdict]])
	if work_group:
		filters.append([doctype, "workshop", "=", work_group])
	if inspector:
		kind, value = _parse_inspector(inspector)
		if is_qi:
			if kind == "name":
				filters.append([doctype, "qc_inspector", "=", value])
			else:  # 没填「查货QC」的旧单按创建人
				filters.append([doctype, "qc_inspector", "is", "not set"])
				filters.append([doctype, "owner", "=", value])
		else:
			if kind != "user":
				return None  # 巡检报告的人员是账号，不按姓名猜
			# 有 QC签名人 看签名人，没有才看创建人
			names = frappe.get_list(
				doctype, filters=filters + [[doctype, "qc_signed_by", "=", value]], pluck="name", limit_page_length=0
			) + frappe.get_list(
				doctype,
				filters=filters + [[doctype, "qc_signed_by", "is", "not set"], [doctype, "owner", "=", value]],
				pluck="name",
				limit_page_length=0,
			)
			if not names:
				return None
			filters.append([doctype, "name", "in", names])
	if search:
		like = "%" + search + "%"
		or_filters = [
			[doctype, "customer_style", "like", like],
			[doctype, "name", "like", like],
			[doctype, "customer", "like", like],
		]
	return filters, or_filters


def _fields_for(doctype):
	common = ["name", "docstatus", "report_date", "customer", "customer_style", "supervisor_signature", "owner", "modified"]
	if doctype == QI:
		return common + ["report_status", "qc_inspector", "inspection_stage", "workshop"]
	extra = ["workshop"] if doctype in WORKSHOP_DOCTYPES else []
	return common + ["verdict", "qc_signed_by"] + extra


def _count(doctype, filters, or_filters):
	"""张数：数据库 COUNT（带权限），以前是取出全部单号再 len()。"""
	rows = frappe.get_list(
		doctype,
		fields=[{"COUNT": "name", "as": "n"}],
		filters=filters,
		or_filters=or_filters,
		order_by=None,
		limit_page_length=0,
	)
	return cint(rows[0].get("n")) if rows else 0


def _collect(
	rows, counts, key, zh, en, doctype, stage, wanted, cache, limit,
	date_start, date_end, status, search, verdict, work_group, inspector, group,
):
	"""查一种单据：计数加到 counts[key]，选中的类型把前 limit 行放进 rows；返回计入合计的张数。"""
	if not frappe.db.exists("DocType", doctype) or not frappe.has_permission(doctype, "read"):
		return 0
	built = _filters_for(
		doctype, stage, date_start, date_end, status, search, verdict, work_group, inspector, group
	)
	if built is None:
		return 0
	filters, or_filters = built
	n = _count(doctype, filters, or_filters)
	counts[key] += n
	if wanted and key not in wanted:
		return 0
	if not n:
		return 0
	for doc in frappe.get_list(
		doctype,
		fields=_fields_for(doctype),
		filters=filters,
		or_filters=or_filters,
		order_by="report_date desc, modified desc",
		limit_start=0,
		limit_page_length=limit,
	):
		result = _verdict(doc.get("report_status") if doctype == QI else doc.get("verdict"))
		who_key, who = _person(doctype, doc, cache)
		rows.append(
			{
				"type": key,
				"type_zh": zh,
				"type_en": en,
				"doctype": doctype,
				"name": doc.name,
				"docstatus": cint(doc.docstatus),
				"report_date": str(doc.report_date) if doc.get("report_date") else "",
				"customer": doc.get("customer") or "",
				"customer_style": doc.get("customer_style") or "",
				"verdict": result,
				"inspector": who or "",
				"inspector_key": who_key,
				"work_group": doc.get("workshop") or "",
				"signed": bool(doc.get("supervisor_signature")),
				"modified": str(doc.modified),
			}
		)
	return n


@frappe.whitelist()
def get_qc_form_list(
	group="qa",
	types=None,
	period="all",
	from_date=None,
	to_date=None,
	status=None,
	search=None,
	start=0,
	page_length=30,
	verdict=None,
	work_group=None,
	inspector=None,
):
	_guard()
	type_defs = GROUPS.get(group)
	if not type_defs:
		frappe.throw(_("未知分类 / Unknown group"))
	start = max(cint(start), 0)
	page_length = min(max(cint(page_length) or 30, 1), MAX_PAGE)
	status = status if status in STATUSES else None
	search = (search or "").strip()[:60]
	verdict = verdict if verdict in VERDICTS else None
	work_group = (work_group or "").strip()[:20] or None
	inspector = (inspector or "").strip()[:140] or None
	cache = {}
	wanted = set(_parse_list(types))
	date_start, date_end = _date_range(period, from_date, to_date)

	rows = []
	counts = {}
	total = 0
	for key, zh, en, main_doctype, main_stage in type_defs:
		counts[key] = 0
		for doctype, stage in _sources(key, main_doctype, main_stage):
			total += _collect(
				rows, counts, key, zh, en, doctype, stage, wanted, cache, start + page_length,
				date_start, date_end, status, search, verdict, work_group, inspector, group,
			)

	rows.sort(key=lambda r: (r["report_date"], r["modified"]), reverse=True)
	page = rows[start : start + page_length]
	for row in page:
		row.pop("modified", None)
	return {
		"group": group,
		"types": [
			{"key": k, "zh": zh, "en": en, "n": counts.get(k, 0), "new_doctype": _new_doctype(k, dt, st)}
			for k, zh, en, dt, st in type_defs
		],
		"rows": page,
		"total": total,
		"has_more": start + page_length < total,
	}


@frappe.whitelist()
def get_qc_form_filter_options(group="qa", period="all", from_date=None, to_date=None):
	"""验货QC / 组别 弹窗的选项：所选日期内该分类单据里出现过的 QC（带张数）和组别。"""
	_guard()
	type_defs = GROUPS.get(group)
	if not type_defs:
		frappe.throw(_("未知分类 / Unknown group"))
	from knitwear_qc.api import WORK_GROUP_ROWS

	date_start, date_end = _date_range(period, from_date, to_date)
	cache = {}
	inspectors = {}
	labels = {}
	groups_seen = {}
	sources = [src for key, _zh, _en, dt, st in type_defs for src in _sources(key, dt, st)]
	for doctype, stage in sources:
		if not frappe.db.exists("DocType", doctype) or not frappe.has_permission(doctype, "read"):
			continue
		filters, _or = _filters_for(doctype, stage, date_start, date_end, None, None, group=group)
		fields = ["qc_inspector", "owner"] if doctype == QI else ["qc_signed_by", "owner"]
		if doctype in WORKSHOP_DOCTYPES:
			fields.append("workshop")
		# 数据库里按人分组计数（以前把所选日期内的单据整行拉回来再在 Python 里数）
		person_fields = [f for f in fields if f != "workshop"]
		for doc in frappe.get_list(
			doctype,
			fields=person_fields + [{"COUNT": "name", "as": "n"}],
			filters=filters,
			group_by=", ".join(person_fields),
			order_by=None,
			limit_page_length=0,
		):
			key, label = _person(doctype, doc, cache)
			if key:
				inspectors[key] = inspectors.get(key, 0) + cint(doc.n)
				labels[key] = label
		if "workshop" in fields:
			for doc in frappe.get_list(
				doctype,
				fields=["workshop", {"COUNT": "name", "as": "n"}],
				filters=filters + [[doctype, "workshop", "is", "set"]],
				group_by="workshop",
				order_by=None,
				limit_page_length=0,
			):
				if doc.get("workshop"):
					groups_seen[doc.workshop] = groups_seen.get(doc.workshop, 0) + cint(doc.n)
	shown = _option_labels(labels)
	return {
		# value = 筛选键（传回 get_qc_form_list 的 inspector），label 只做显示
		"inspectors": [
			{"value": k, "label": shown[k], "n": v}
			for k, v in sorted(inspectors.items(), key=lambda kv: (-kv[1], shown[kv[0]], kv[0]))
		],
		"work_group_rows": [list(row) for row in WORK_GROUP_ROWS],
		"work_group_counts": groups_seen,
		"verdicts": list(VERDICTS),
	}
