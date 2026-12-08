"""Whitelisted endpoints for the 中转仓 page."""

import json

import frappe
from frappe import _
from frappe.utils import cint, get_datetime, getdate, now_datetime, nowdate

from transit_warehouse import factory, service, shipment
from transit_warehouse.domain import rules

# 看板一次最多显示的外发单张数（超过时返回 truncated，页面提示缩小范围）
BOARD_LIMIT = 2000

BOARD_FIELDS = [
	"name", "production_order", "style_no", "customer", "stage", "work_group", "work_process",
	"dispatch_time", "qty", "received_qty", "owed_qty", "receive_status", "last_receipt_time",
	"shipment", "sign_status", "transferred_qty", "source_dispatch", "from_group",
]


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


def _clean_filters(filters):
	filters = _json(filters, {}) or {}
	status = filters.get("status") or rules.FILTER_OPEN
	if status not in (rules.FILTER_OPEN, rules.FILTER_DONE, rules.FILTER_ALL):
		status = rules.FILTER_OPEN
	period = (filters.get("period") or "").strip()
	from_date = (filters.get("from_date") or "").strip()
	to_date = (filters.get("to_date") or "").strip()
	if period in rules.PERIODS:
		# 按站点时区的今天算，选了快捷范围就覆盖自定义日期
		start, end = rules.period_range(period, getdate(nowdate()))
		from_date, to_date = str(start), str(end)
	else:
		period = ""
	return {
		"style": (filters.get("style") or "").strip(),
		"work_groups": _list(filters.get("work_groups")),
		"processes": _list(filters.get("processes")),
		"status": status,
		"period": period,
		"from_date": from_date,
		"to_date": to_date,
	}


@frappe.whitelist()
def get_board(filters=None, sort="desc"):
	"""织机 / 缝盘 / 后整 areas → 组别 → 外发单 cards with 已发 / 已收 / 欠数."""
	clean = _clean_filters(filters)
	db_filters = []
	if clean["status"] == rules.FILTER_OPEN:
		db_filters.append(["owed_qty", ">", 0])
	elif clean["status"] == rules.FILTER_DONE:
		db_filters.append(["owed_qty", "<=", 0])
	if clean["from_date"]:
		db_filters.append(["dispatch_time", ">=", clean["from_date"] + " 00:00:00"])
	if clean["to_date"]:
		db_filters.append(["dispatch_time", "<=", clean["to_date"] + " 23:59:59"])
	if clean["work_groups"]:
		db_filters.append(["work_group", "in", clean["work_groups"]])
	if clean["processes"]:
		db_filters.append(["work_process", "in", clean["processes"]])
	or_filters = None
	if clean["style"]:
		# 款号 / 生产单号在数据库里筛（以前取完 BOARD_LIMIT 条再在 Python 里筛，旧款号会搜不到）
		like = "%" + clean["style"].replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
		or_filters = [["style_no", "like", like], ["production_order", "like", like]]
	rows = frappe.get_list(
		service.DISPATCH, filters=db_filters, or_filters=or_filters, fields=BOARD_FIELDS,
		order_by="dispatch_time desc", limit_page_length=BOARD_LIMIT + 1,
	)
	truncated = len(rows) > BOARD_LIMIT
	rows = [dict(r, dispatch_time=str(r.dispatch_time or ""), last_receipt_time=str(r.last_receipt_time or "")) for r in rows[:BOARD_LIMIT]]
	return {
		"areas": rules.build_board(rows, clean, "asc" if sort == "asc" else "desc"),
		# 超过上限：只显示最近 BOARD_LIMIT 张，页面提示加日期范围或款号
		"truncated": truncated,
		"limit": BOARD_LIMIT,
		"stages": list(rules.STAGES),
		"group_rows": {stage: [list(r) for r in rules.group_rows(stage)] for stage in rules.STAGES},
		"can_dispatch": bool(frappe.has_permission(service.DISPATCH, "create")),
		"can_receive": bool(frappe.has_permission(service.RECEIPT, "create")),
		"can_arrive": bool(frappe.has_permission(service.PIECE_ARRIVAL, "create")),
		"range": {"period": clean["period"], "from_date": clean["from_date"], "to_date": clean["to_date"]},
	}


@frappe.whitelist()
def search_orders(query=""):
	query = (query or "").strip()
	if not query:
		return []
	return frappe.get_list(
		service.ORDER, fields=["name", "style_no", "qty"],
		or_filters=[["style_no", "like", "%" + query + "%"], ["name", "like", "%" + query + "%"]],
		order_by="modified desc", limit_page_length=20,
	)


def _breakdown(order_name):
	try:
		from garment_measurement.breakdown import order_breakdown_rows
		from garment_measurement.rules import breakdown_matrix
	except ImportError:
		return {"sizes": [], "lines": [], "total": 0, "production_total": 0}
	rows, sizes, _run = order_breakdown_rows(order_name)
	return breakdown_matrix(rows, sizes)


def _dispatched_cells(order_name, stage=None):
	filters = {"production_order": order_name}
	if stage:
		filters["stage"] = stage
	names = frappe.get_all(service.DISPATCH, filters=filters, pluck="name", ignore_permissions=True)
	cells = {}
	if names:
		for row in frappe.get_all(
			"Transit Dispatch Item", filters={"parent": ["in", names], "parenttype": service.DISPATCH},
			fields=["po_no", "color_name", "size_code", "qty"], ignore_permissions=True,
		):
			key = "\x1f".join(rules.cell_key(row.po_no, row.color_name, row.size_code))
			cells[key] = cells.get(key, 0) + int(row.qty or 0)
	return cells


@frappe.whitelist()
def get_order_context(production_order):
	"""Order header, 分PO分色分码 breakdown and what each area has already sent / received."""
	if not frappe.has_permission(service.ORDER, "read", doc=production_order):
		frappe.throw(_("没有权限查看这张生产单"), frappe.PermissionError)
	info = service.order_info(production_order)
	summary = {stage: {"qty": 0, "received_qty": 0, "owed_qty": 0, "count": 0} for stage in rules.STAGES}
	for row in frappe.get_all(
		service.DISPATCH, filters={"production_order": production_order},
		fields=["stage", "qty", "transferred_qty", "received_qty", "owed_qty"], ignore_permissions=True,
	):
		if row.stage in summary:
			s = summary[row.stage]
			s["qty"] += rules.net_qty(row)
			s["received_qty"] += int(row.received_qty or 0)
			s["owed_qty"] += int(row.owed_qty or 0)
			s["count"] += 1
	return {
		"order": info,
		"breakdown": _breakdown(production_order),
		"summary": summary,
		"sent_cells": {stage: _dispatched_cells(production_order, stage) for stage in rules.STAGES},
	}


@frappe.whitelist()
def get_processes(stage=None, include_disabled=0):
	# 看板筛选要能选到停用的旧工序（旧外发单还用着），发货选工序只给启用的
	filters = {} if cint(include_disabled) else {"enabled": 1}
	rows = frappe.get_all(
		service.PROCESS, filters=filters, fields=["name", "stage", "enabled"],
		order_by="sort_order asc, process_name asc", limit_page_length=500,
	)
	return [r for r in rows if not stage or not r.stage or r.stage == stage]


@frappe.whitelist(methods=["POST"])
def add_process(process_name, stage=None):
	"""手动添加工序 from the dispatch dialog. Returns the existing one if the name is taken."""
	name = (process_name or "").strip()
	if not name:
		frappe.throw(_("请填写工序名称"))
	if len(name) > 60:
		frappe.throw(_("工序名称太长"))
	if frappe.db.exists(service.PROCESS, name):
		doc = frappe.get_doc(service.PROCESS, name)
		if not doc.enabled:
			frappe.throw(_("工序 {0} 已停用，请联系主管启用").format(name))
		return {"name": doc.name, "stage": doc.stage or ""}
	if stage and stage not in rules.STAGES:
		stage = ""
	doc = frappe.get_doc({"doctype": service.PROCESS, "process_name": name, "stage": stage or "", "enabled": 1})
	doc.insert()
	return {"name": doc.name, "stage": doc.stage or ""}


# ---- 发货单：保存（草稿）→ 提交（签名确认发货）→ 在途 → 外发扫码签收

def _shipment_payload(doc):
	return {
		"name": doc.name, "docstatus": doc.docstatus, "status": doc.shipment_status, "stage": doc.stage,
		"work_group": doc.work_group, "dispatch_time": str(doc.dispatch_time or ""), "remarks": doc.remarks or "",
		"package_count": doc.package_count or 0, "plate_no": doc.plate_no or "",
		"total_qty": doc.total_qty, "sender_name": doc.sender_name or "", "receiver_name": doc.receiver_name or "",
		"received_at": str(doc.received_at or ""),
		"photos": shipment.photo_list(doc),
		"is_transfer": doc.get("is_transfer") or 0, "from_group": doc.get("from_group") or "",
		"items": [{"production_order": r.production_order, "style_no": r.style_no, "work_process": r.work_process,
			"order_qty": r.order_qty, "qty": r.qty, "dispatch": r.dispatch or "",
			"colors": rules.color_lines(r.get("color_lines") or [])[1]} for r in doc.items],
	}


@frappe.whitelist(methods=["POST"])
def save_shipment(stage, work_group, lines, name=None, dispatch_time=None, remarks=None, package_count=None, plate_no=None,
		photos=None):
	"""保存发货单草稿（新建或修改）。确认发货前可以反复保存。"""
	errors, clean = rules.shipment_lines(_json(lines, []))
	if errors:
		frappe.throw("<br>".join(frappe.utils.escape_html(e) for e in errors), title=_("不能保存"))
	if len(clean) > 50:
		frappe.throw(_("一张发货单最多 50 行"))
	if name:
		doc = frappe.get_doc(shipment.SHIPMENT, name)
		if doc.docstatus != 0:
			frappe.throw(_("发货单 {0} 已确认发货，不能修改").format(name))
	else:
		doc = frappe.new_doc(shipment.SHIPMENT)
	doc.stage = stage
	doc.work_group = work_group
	doc.dispatch_time = get_datetime(dispatch_time) if dispatch_time else (doc.dispatch_time or now_datetime())
	doc.remarks = remarks or ""
	try:
		doc.package_count = rules.optional_count(package_count)
	except ValueError as exc:
		frappe.throw(str(exc))
	doc.plate_no = rules.clean_plate(plate_no)
	try:
		urls = rules.clean_photos(_json(photos, []))
	except ValueError as exc:
		frappe.throw(str(exc))
	doc.photo_1, doc.photo_2 = (urls + ["", ""])[:2]
	doc.set("items", clean)
	doc.save()
	return _shipment_payload(doc)


@frappe.whitelist()
def get_shipment(name):
	doc = frappe.get_doc(shipment.SHIPMENT, name)
	doc.check_permission("read")
	return _shipment_payload(doc)


@frappe.whitelist()
def list_shipments(status="草稿", limit=20):
	"""发货弹窗里的「未提交草稿」和「在途（待签收）」列表。"""
	if status not in (rules.SHIP_DRAFT, rules.SHIP_IN_TRANSIT):
		status = rules.SHIP_DRAFT
	return frappe.get_list(
		shipment.SHIPMENT, filters={"shipment_status": status, "docstatus": 0 if status == rules.SHIP_DRAFT else 1},
		fields=["name", "stage", "work_group", "total_qty", "dispatch_time", "shipped_at", "owner", "sender_name",
			"is_transfer", "from_group"],
		order_by="modified desc", limit_page_length=min(cint(limit) or 20, 100),
	)


@frappe.whitelist(methods=["POST"])
def confirm_shipment(name, signature):
	"""提交：发货人触屏签名后确认发货。单据锁定，生成外发单，状态在途，等分厂收货员签收。"""
	doc = frappe.get_doc(shipment.SHIPMENT, name)
	if doc.docstatus != 0:
		frappe.throw(_("发货单 {0} 已经确认发货").format(name))
	try:
		doc.sender_signature = rules.check_signature(signature)
	except ValueError as exc:
		frappe.throw(str(exc))
	doc.submit()
	return shipment.status_info(doc.name)


@frappe.whitelist()
def get_shipment_status(name):
	return shipment.status_info(name)


@frappe.whitelist(methods=["POST"])
def delete_draft(name):
	doc = frappe.get_doc(shipment.SHIPMENT, name)
	if doc.docstatus != 0:
		frappe.throw(_("已确认发货的发货单不能删除，只能由经理取消"))
	doc.delete()
	return True


@frappe.whitelist()
def get_my_access():
	"""Which parts of the page this user gets: staff board and / or 分厂签收."""
	staff = factory.is_staff() or frappe.session.user == "Administrator"
	factories = factory.user_factories() if rules.ROLE_FACTORY in frappe.get_roles() else []
	return {
		"staff": staff,
		# 管理员 / 主管自带所有角色：只有真的登记在某个分厂里才显示「分厂签收」
		"factory_receiver": bool(factories) or (rules.ROLE_FACTORY in frappe.get_roles() and not staff),
		"factories": factories,
	}


@frappe.whitelist()
def get_factory_shipments():
	"""分厂收货员：发给自己分厂的在途（待签收）和最近已签收的发货单。"""
	if rules.ROLE_FACTORY not in frappe.get_roles():
		frappe.throw(_("只有分厂收货员可以查看"), frappe.PermissionError)
	return factory.my_shipments()


@frappe.whitelist(methods=["POST"])
def factory_sign_shipment(name, signature):
	"""分厂收货员登录 App 签收发给自己分厂的发货单（别的分厂的签不了）。"""
	return factory.sign_as_factory(name, signature)


@frappe.whitelist()
def get_transferable():
	"""组别主管（分厂收货员）：自己分厂组别已签收、还欠着中转仓的外发单，可以转发给别的组别。"""
	if rules.ROLE_FACTORY not in frappe.get_roles():
		frappe.throw(_("只有分厂收货员可以转发"), frappe.PermissionError)
	return factory.transferable_dispatches()


@frappe.whitelist(methods=["POST"])
def factory_transfer(to_group, lines, signature, remarks=None, photos=None, package_count=None, plate_no=None):
	"""组别转发：把已签收的货从自己组别发给别的组别（同一类别），生成转发发货单 = 在途，由那个组别的分厂签收。"""
	try:
		urls = rules.clean_photos(_json(photos, []))
		count = rules.optional_count(package_count)
	except ValueError as exc:
		frappe.throw(str(exc))
	return factory.transfer_to_group(
		to_group, _json(lines, []), signature, remarks=remarks or "", photos=urls,
		package_count=count, plate_no=rules.clean_plate(plate_no),
	)


@frappe.whitelist()
def get_open_dispatches(query="", limit=60, stages=None, work_groups=None, processes=None):
	"""收货 dialog: dispatches still owing, newest first, filtered by 款号 / 组别 / 工序 / 单号
	plus the optional 织机/缝盘/后整 · 组别 · 工序 filter buttons (each multi-select)."""
	query = (query or "").strip()
	filters = [["owed_qty", ">", 0]]
	stages = [s for s in _list(stages) if s in rules.STAGES]
	if stages:
		filters.append(["stage", "in", stages])
	work_groups = _list(work_groups)
	if work_groups:
		filters.append(["work_group", "in", work_groups])
	processes = _list(processes)
	if processes:
		filters.append(["work_process", "in", processes])
	kwargs = {}
	if query:
		like = "%" + query + "%"
		kwargs["or_filters"] = [
			["style_no", "like", like], ["production_order", "like", like], ["work_group", "=", query],
			["work_process", "like", like], ["name", "like", like],
		]
	return frappe.get_list(
		service.DISPATCH, filters=filters, fields=BOARD_FIELDS,
		order_by="dispatch_time desc", limit_page_length=min(cint(limit) or 60, 200), **kwargs,
	)


@frappe.whitelist()
def get_dispatch(name):
	doc = frappe.get_doc(service.DISPATCH, name)
	doc.check_permission("read")
	received, received_cells, _last = service.received_by_dispatch(doc.name)
	cells = []
	for row in doc.items:
		key = rules.cell_key(row.po_no, row.color_name, row.size_code)
		got = received_cells.get(key, 0)
		cells.append({
			"po_no": key[0], "color_name": key[1], "size_code": key[2],
			"qty": int(row.qty or 0), "received_qty": got, "owed_qty": max(int(row.qty or 0) - got, 0),
		})
	got_colors = service.received_colors_by_dispatch(doc.name)
	colors, seen = [], {}
	for row in doc.get("colors") or []:
		# 同一颜色分两行发：合成一行收
		if row.color_name in seen:
			c = seen[row.color_name]
			c["qty"] += int(row.qty or 0)
			c["package_count"] += int(row.package_count or 0)
		else:
			c = seen[row.color_name] = {"color_name": row.color_name, "qty": int(row.qty or 0), "package_count": int(row.package_count or 0)}
			colors.append(c)
	for c in colors:
		c["received_qty"] = got_colors.get(c["color_name"], 0)
		c["owed_qty"] = max(c["qty"] - c["received_qty"], 0)
	receipts = frappe.get_list(
		service.RECEIPT, filters={"dispatch": doc.name}, fields=["name", "receipt_time", "qty", "owner"],
		order_by="receipt_time desc", limit_page_length=50,
	)
	sizes = []
	for c in cells:
		if c["size_code"] not in sizes:
			sizes.append(c["size_code"])
	if sizes:
		order_sizes = _breakdown(doc.production_order)["sizes"]
		sizes = [s for s in order_sizes if s in sizes] + [s for s in sizes if s not in order_sizes]
	return {
		"dispatch": {f: doc.get(f) for f in BOARD_FIELDS},
		"received_qty": received,
		"cells": cells,
		"colors": colors,
		"sizes": sizes,
		"receipts": receipts,
	}


@frappe.whitelist(methods=["POST"])
def create_receipt(dispatch, qty=None, items=None, receipt_time=None, remarks=None, signature=None, colors=None):
	"""签字收货：必须有收货人触屏签名（validate_receipt 也拦）。外发单分了颜色就按颜色一行一行收（colors）。"""
	try:
		cells = rules.normalize_cells(_json(items, []))
		total = rules.to_qty(qty)
	except ValueError as exc:
		frappe.throw(str(exc))
	color_errors, color_rows = rules.color_lines(_json(colors, []))
	if color_errors:
		frappe.throw("<br>".join(frappe.utils.escape_html(e) for e in color_errors))
	if color_rows and not cells:
		total = sum(c["qty"] for c in color_rows)
	doc = frappe.get_doc({
		"doctype": service.RECEIPT,
		"dispatch": dispatch,
		"qty": sum(cells.values()) if cells else total,
		"items": rules.cells_to_items(cells),
		"colors": color_rows,
		"receipt_time": get_datetime(receipt_time) if receipt_time else now_datetime(),
		"remarks": remarks or "",
		"receiver_signature": signature or "",
	})
	doc.insert()
	return doc.name


# ---- 收片（国内来片）----

@frappe.whitelist()
def get_piece_colors(production_order):
	"""收片弹窗的颜色候选：生产单分PO细数里的颜色（没有细数就空，手填）。"""
	if not frappe.has_permission(service.ORDER, "read", doc=production_order):
		frappe.throw(_("没有权限查看这张生产单"), frappe.PermissionError)
	colors = []
	for line in _breakdown(production_order).get("lines") or []:
		color = (line.get("color_name") or "").strip()
		if color and color not in colors:
			colors.append(color)
	return colors


@frappe.whitelist()
def list_piece_arrivals(limit=10):
	rows = frappe.get_list(
		service.PIECE_ARRIVAL, fields=["name", "production_order", "style_no", "arrival_time", "total_qty", "owner", "docstatus", "signed_by"],
		filters={"docstatus": ["<", 2]}, order_by="arrival_time desc", limit_page_length=min(max(cint(limit), 1), 50),
	)
	names = [r.name for r in rows]
	items = {}
	if names:
		for it in frappe.get_all(
			"Transit Piece Arrival Item", filters={"parent": ["in", names], "parenttype": service.PIECE_ARRIVAL},
			fields=["parent", "work_group", "piece_type", "color_name", "qty"], order_by="idx asc", ignore_permissions=True,
		):
			items.setdefault(it.parent, []).append(it)
	return [dict(r, arrival_time=str(r.arrival_time or ""), items=items.get(r.name, [])) for r in rows]


@frappe.whitelist(methods=["POST"])
def create_piece_arrival(production_order, lines, arrival_time=None, remarks=None, signature=None):
	"""收片：选款号 → 多条 组别（JTL / CN）+ 类型（织片 / 成衣）+ 颜色（可不填）+ 件数 → 收片人签字提交。
	没带签名只保存草稿（之后在单据上「签字提交」）。"""
	try:
		rows = rules.normalize_piece_lines(_json(lines, []))
	except ValueError as exc:
		frappe.throw(str(exc))
	doc = frappe.get_doc({
		"doctype": service.PIECE_ARRIVAL,
		"production_order": production_order,
		"arrival_time": get_datetime(arrival_time) if arrival_time else now_datetime(),
		"items": rows,
		"remarks": remarks or "",
		"receiver_signature": signature or "",
	})
	doc.insert()
	if signature:
		doc.submit()
	return {"name": doc.name, "total_qty": doc.total_qty, "style_no": doc.style_no, "docstatus": doc.docstatus}


@frappe.whitelist(methods=["POST"])
def sign_piece_arrival(name, signature):
	"""草稿收片单：收片人签字 → 提交（提交后锁定）。"""
	doc = frappe.get_doc(service.PIECE_ARRIVAL, name)
	if doc.docstatus != 0:
		frappe.throw(_("收片单 {0} 已提交").format(name))
	doc.check_permission("submit")
	doc.receiver_signature = signature or ""
	doc.submit()
	return {"name": doc.name, "docstatus": doc.docstatus, "signed_by": doc.signed_by}
