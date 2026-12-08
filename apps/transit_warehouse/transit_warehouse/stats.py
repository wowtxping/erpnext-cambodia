"""中转仓数据看板 /desk/transit-stats 的接口。

中转仓的人（收发员 / 主管 / 生产经理）看全部；分厂收货员只看自己分厂登记的「类别 + 组别」。
计算在 domain/stats.py（离线可测），这里只负责取数和权限。
"""

import io
import json

import frappe
from frappe import _
from frappe.utils import getdate, nowdate

from transit_warehouse import factory, service
from transit_warehouse.domain import rules, stats

DISPATCH_FIELDS = [
	"name", "production_order", "style_no", "customer", "stage", "work_group", "work_process", "dispatch_time",
	"qty", "received_qty", "owed_qty", "transferred_qty", "sign_status", "from_group", "source_dispatch",
]
RECEIPT_FIELDS = [
	"name", "dispatch", "production_order", "style_no", "customer", "stage", "work_group", "work_process",
	"receipt_time", "qty",
]
DETAIL_LIMIT = 300


def _json(value, default):
	if value in (None, ""):
		return default
	if isinstance(value, str):
		try:
			return json.loads(value)
		except ValueError:
			frappe.throw(_("参数格式不对"))
	return value


def _list(value):
	value = _json(value, [])
	if isinstance(value, str):
		value = [value]
	return [str(v).strip() for v in value or [] if str(v).strip()]


def _scope():
	"""None = 全部（中转仓的人）；set = 分厂收货员能看的 '类别|组别'。"""
	user = frappe.session.user
	if user == "Administrator" or factory.is_staff(user):
		return None
	if rules.ROLE_FACTORY in frappe.get_roles(user):
		return set(factory.user_group_keys(user))
	frappe.throw(_("没有权限查看中转仓数据看板"), frappe.PermissionError)


def clean_filters(filters):
	f = _json(filters, {}) or {}
	period = (f.get("period") or "").strip()
	from_date = (f.get("from_date") or "").strip()
	to_date = (f.get("to_date") or "").strip()
	if period in rules.PERIODS:
		start, end = rules.period_range(period, getdate(nowdate()))
		from_date, to_date = str(start), str(end)
	else:
		period = ""
	status = f.get("status") or rules.FILTER_ALL
	if status not in (rules.FILTER_OPEN, rules.FILTER_DONE, rules.FILTER_ALL):
		status = rules.FILTER_ALL
	return {
		"mode": stats.clean_mode(f.get("mode")),
		"period": period,
		"from_date": from_date,
		"to_date": to_date,
		"stages": [s for s in _list(f.get("stages")) if s in rules.STAGES],
		"work_groups": _list(f.get("work_groups")),
		"processes": _list(f.get("processes")),
		"text": (f.get("text") or "").strip(),
		"status": status,
		"dims": stats.clean_dims(_list(f.get("dims"))),
	}


def _range(field, clean):
	out = []
	if clean["from_date"]:
		out.append([field, ">=", clean["from_date"] + " 00:00:00"])
	if clean["to_date"]:
		out.append([field, "<=", clean["to_date"] + " 23:59:59"])
	return out


def _db_filters(field, clean, group_in_db=True):
	out = _range(field, clean)
	if clean["stages"]:
		out.append(["stage", "in", clean["stages"]])
	if clean["processes"]:
		out.append(["work_process", "in", clean["processes"]])
	if group_in_db and clean["work_groups"]:
		out.append(["work_group", "in", clean["work_groups"]])
	return out


def _facts(clean, keys):
	# 权限已在 _scope 判断；分厂收货员在 DocType 上没有读权限，按组别在 domain 里过滤
	if clean["mode"] == stats.MODE_FLOW:
		# 转出要算到 from_group 头上，所以组别不能在数据库里先筛
		dispatches = frappe.get_all(service.DISPATCH, filters=_db_filters("dispatch_time", clean, group_in_db=False),
			fields=DISPATCH_FIELDS, order_by="dispatch_time desc", limit_page_length=0, ignore_permissions=True)
		receipts = frappe.get_all(service.RECEIPT, filters=_db_filters("receipt_time", clean),
			fields=RECEIPT_FIELDS, order_by="receipt_time desc", limit_page_length=0, ignore_permissions=True)
		facts = stats.flow_facts(dispatches, receipts)
	else:
		dispatches = frappe.get_all(service.DISPATCH, filters=_db_filters("dispatch_time", clean),
			fields=DISPATCH_FIELDS, order_by="dispatch_time desc", limit_page_length=0, ignore_permissions=True)
		facts = stats.batch_facts(dispatches, clean["status"])
	return stats.filter_facts(facts, clean["stages"], clean["work_groups"], clean["processes"], clean["text"], keys)


def _process_order():
	return frappe.get_all("Transit Process", order_by="sort_order asc, name asc", pluck="name", ignore_permissions=True)


def _group_options(keys):
	"""组别 picker rows per 类别 (receivers: only their own groups)."""
	out = {}
	for stage in rules.STAGES:
		groups = rules.group_order(stage)
		if keys is not None:
			groups = [g for g in groups if rules.factory_group_key(stage, g) in keys]
		out[stage] = groups
	return out


@frappe.whitelist()
def get_stats(filters=None):
	keys = _scope()
	clean = clean_filters(filters)
	facts = _facts(clean, keys)
	receiver = keys is not None
	return {
		"filters": clean,
		"receiver": receiver,
		"factories": factory.user_factories() if receiver else [],
		"totals": stats.totals(facts),
		"stages": stats.stage_totals(facts),
		"top_groups": stats.top_groups(facts, clean["mode"]),
		"tree": stats.build_tree(facts, clean["dims"], clean["mode"], _process_order()),
		"days": stats.all_days(facts),
		"columns": stats.columns(clean["mode"], receiver),
		"dimensions": [{"key": k, "label": v} for k, v in stats.DIMENSIONS],
		"group_options": _group_options(keys),
		"processes": _process_order(),
	}


@frappe.whitelist()
def get_detail(filters=None, path=None):
	"""One table row → the 外发单 / 收货单 behind it."""
	keys = _scope()
	clean = clean_filters(filters)
	facts = stats.match_path(_facts(clean, keys), _json(path, {}))
	facts.sort(key=lambda f: f.get("time") or "", reverse=True)
	return {"rows": facts[:DETAIL_LIMIT], "total": len(facts), "receiver": keys is not None}


def _label_filters(clean):
	bits = []
	bits.append("口径：" + ("按发生日期" if clean["mode"] == stats.MODE_FLOW else "按外发批次（发出日期）"))
	if clean["from_date"] or clean["to_date"]:
		bits.append("日期：{} ~ {}".format(clean["from_date"] or "…", clean["to_date"] or "…"))
	else:
		bits.append("日期：全部")
	for key, label in (("stages", "类别"), ("work_groups", "组别"), ("processes", "工序")):
		if clean[key]:
			bits.append("{}：{}".format(label, "、".join(clean[key])))
	if clean["text"]:
		bits.append("款号含：" + clean["text"])
	if clean["mode"] == stats.MODE_BATCH and clean["status"] != rules.FILTER_ALL:
		bits.append("只看：" + ("有欠数" if clean["status"] == rules.FILTER_OPEN else "已收齐"))
	return "　".join(bits)


@frappe.whitelist()
def export_stats(filters=None):
	"""Excel：汇总（按所选维度，带小计）+ 明细。"""
	from openpyxl import Workbook
	from openpyxl.styles import Alignment, Font, PatternFill

	keys = _scope()
	clean = clean_filters(filters)
	receiver = keys is not None
	facts = _facts(clean, keys)
	dims = clean["dims"]
	cols = stats.columns(clean["mode"], receiver)
	tree = stats.build_tree(facts, dims, clean["mode"], _process_order(), with_days=False)
	bold = Font(bold=True)
	head_fill = PatternFill("solid", fgColor="E2E8F0")
	sub_fill = PatternFill("solid", fgColor="F8FAFC")

	wb = Workbook()
	ws = wb.active
	ws.title = "汇总"
	ws.append(["中转仓数据看板"])
	ws["A1"].font = Font(bold=True, size=14)
	ws.append([_label_filters(clean)])
	ws.append([])
	header = [stats.DIM_LABELS[d] for d in dims] + [h for _, h in cols]
	ws.append(header)
	for c in ws[ws.max_row]:
		c.font, c.fill = bold, head_fill
	header_row = ws.max_row
	for row in stats.flatten(tree, dims):
		ws.append(row["cells"] + [row["totals"].get(m) for m, _ in cols])
		if not row["leaf"]:
			for c in ws[ws.max_row]:
				c.font, c.fill = bold, sub_fill
	t = stats.totals(facts)
	ws.append(["合计"] + [""] * (len(dims) - 1) + [t.get(m) for m, _ in cols])
	for c in ws[ws.max_row]:
		c.font, c.fill = bold, head_fill
	ws.freeze_panes = ws.cell(row=header_row + 1, column=len(dims) + 1)
	for i in range(len(header)):
		ws.column_dimensions[chr(65 + i)].width = 14 if i < len(dims) else 11

	ds = wb.create_sheet("明细")
	if clean["mode"] == stats.MODE_FLOW:
		detail_head = ["类型", "单号", "时间", "类别", "组别", "款号", "生产单", "工序", "客户", "发出", "转出", "收回", "说明"]
	else:
		detail_head = ["外发单", "发出时间", "类别", "组别", "款号", "生产单", "工序", "客户", "签收", "发", "收", "欠", "转出", "说明"]
	ds.append(detail_head)
	for c in ds[1]:
		c.font, c.fill = bold, head_fill
	for f in sorted(facts, key=lambda f: f.get("time") or "", reverse=True):
		note = ""
		if f.get("from_group") and f["kind"] == stats.KIND_DISPATCH:
			note = "转自 " + f["from_group"]
		elif f.get("to_group"):
			note = "转给 " + f["to_group"]
		elif f.get("dispatch"):
			note = "外发单 " + f["dispatch"]
		if clean["mode"] == stats.MODE_FLOW:
			ds.append([f["kind"], f["ref"], f["time"][:16], f["stage"], f["work_group"], f["style"], f["production_order"],
				f["work_process"], f["customer"], f["sent"] or None, f["transferred"] or None, f["received"] or None, note])
		else:
			ds.append([f["ref"], f["time"][:16], f["stage"], f["work_group"], f["style"], f["production_order"],
				f["work_process"], f["customer"], f["sign_status"], f["sent"], f["received"], f["owed"],
				f["transferred"] or None, note])
	ds.freeze_panes = "A2"
	for i in range(len(detail_head)):
		ds.column_dimensions[chr(65 + i)].width = 13
	for sheet in (ws, ds):
		for row in sheet.iter_rows():
			for c in row:
				c.alignment = Alignment(vertical="center")

	buf = io.BytesIO()
	wb.save(buf)
	stamp = (clean["from_date"] or "") + ("_" + clean["to_date"] if clean["to_date"] else "")
	frappe.response["filename"] = "中转仓数据看板{}.xlsx".format("_" + stamp if stamp else "")
	frappe.response["filecontent"] = buf.getvalue()
	frappe.response["type"] = "binary"
