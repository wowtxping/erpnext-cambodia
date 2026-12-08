"""Frappe-side logic for 外发单 / 收货单 (validation and running totals)."""

import frappe
from frappe import _
from frappe.utils import now_datetime

from transit_warehouse.domain import rules

DISPATCH = "Transit Dispatch"
RECEIPT = "Transit Receipt"
PROCESS = "Transit Process"
PIECE_ARRIVAL = "Transit Piece Arrival"
ORDER = "Production Order"


def _throw(errors):
	if errors:
		frappe.throw("<br>".join(frappe.utils.escape_html(e) for e in errors), title=_("不能保存"))


def _cells(doc):
	try:
		return rules.normalize_cells([row.as_dict() for row in doc.get("items") or []])
	except ValueError as exc:
		frappe.throw(str(exc))


def _set_cells(doc, cells):
	doc.set("items", rules.cells_to_items(cells))


def order_info(order_name):
	if not frappe.db.exists(ORDER, order_name):
		frappe.throw(_("生产单 {0} 不存在").format(order_name))
	order = frappe.get_doc(ORDER, order_name)
	return {
		"name": order.name,
		"style_no": order.get("style_no") or "",
		"customer": order.get("customer") or "",
		"qty": order.get("qty") or 0,
	}


def received_by_dispatch(dispatch, exclude_receipt=None):
	"""(total received, {cell: qty}, last receipt time) from saved receipts."""
	filters = {"dispatch": dispatch}
	if exclude_receipt:
		filters["name"] = ["!=", exclude_receipt]
	receipts = frappe.get_all(RECEIPT, filters=filters, fields=["name", "qty", "receipt_time"], ignore_permissions=True)
	total = sum(int(r.qty or 0) for r in receipts)
	last = max((r.receipt_time for r in receipts if r.receipt_time), default=None)
	cells = {}
	names = [r.name for r in receipts]
	if names:
		for row in frappe.get_all(
			"Transit Receipt Item", filters={"parent": ["in", names], "parenttype": RECEIPT},
			fields=["po_no", "color_name", "size_code", "qty"], ignore_permissions=True,
		):
			key = rules.cell_key(row.po_no, row.color_name, row.size_code)
			cells[key] = cells.get(key, 0) + int(row.qty or 0)
	return total, cells, last


def received_colors_by_dispatch(dispatch, exclude_receipt=None):
	"""{color: qty} already received against this 外发单 (分颜色收回)."""
	filters = {"dispatch": dispatch}
	if exclude_receipt:
		filters["name"] = ["!=", exclude_receipt]
	names = frappe.get_all(RECEIPT, filters=filters, pluck="name", ignore_permissions=True)
	if not names:
		return {}
	rows = frappe.get_all("Transit Color Line", filters={"parent": ["in", names], "parenttype": RECEIPT},
		fields=["color_name", "qty"], ignore_permissions=True)
	return rules.color_totals(rows)


def _colors(doc):
	errors, colors = rules.color_lines([row.as_dict() for row in doc.get("colors") or []])
	_throw(errors)
	doc.set("colors", colors)
	return colors


def transferred_by_dispatch(dispatch):
	"""Qty this 外发单's group forwarded to other groups (sum of the 外发单 generated from it)."""
	rows = frappe.get_all(DISPATCH, filters={"source_dispatch": dispatch}, pluck="qty", ignore_permissions=True)
	return sum(int(q or 0) for q in rows)


LOCKED_FIELDS = ("production_order", "stage", "work_group", "work_process", "qty", "dispatch_time", "shipment",
	"source_dispatch", "from_group")


def _guard_locked_dispatch(doc):
	"""外发单从已确认发货的发货单生成：不能改，除非经理取消发货单。"""
	if doc.is_new():
		if not doc.shipment and not frappe.flags.in_install and not frappe.flags.in_migrate:
			roles = frappe.get_roles()
			if "Transit Warehouse Manager" not in roles and "System Manager" not in roles:
				frappe.throw(_("请在中转仓主页用「发货」填发货单，签名确认发货后自动生成外发单"))
		return
	if frappe.flags.transit_allow_dispatch_edit:
		return
	before = doc.get_doc_before_save()
	if before and before.shipment:
		changed = [f for f in LOCKED_FIELDS if str(before.get(f) or "") != str(doc.get(f) or "")]
		if changed or len(before.items or []) != len(doc.items or []) or len(before.get("colors") or []) != len(doc.get("colors") or []):
			frappe.throw(_("外发单来自已确认发货的发货单 {0}，不能修改。如需修改，请经理取消发货单后重新发货。").format(before.shipment))


def validate_dispatch(doc):
	_guard_locked_dispatch(doc)
	info = order_info(doc.production_order)
	doc.style_no = info["style_no"]
	doc.customer = info["customer"]
	doc.work_group = (doc.work_group or "").strip()
	if doc.stage not in rules.STAGES:
		frappe.throw(_("请选择区域：织机、缝盘或后整"))
	if not rules.is_valid_group(doc.stage, doc.work_group):
		frappe.throw(_("组别 {0} 不在{1}组别里").format(doc.work_group, doc.stage))
	process_stage = frappe.db.get_value(PROCESS, doc.work_process, "stage")
	if process_stage and process_stage != doc.stage:
		frappe.throw(_("工序 {0} 属于{1}，不能用在{2}").format(doc.work_process, process_stage, doc.stage))
	if not doc.dispatch_time:
		doc.dispatch_time = now_datetime()
	cells = _cells(doc)
	_set_cells(doc, cells)
	if cells:
		doc.qty = sum(cells.values())
	colors = _colors(doc)
	if colors and not cells:
		doc.qty = sum(c["qty"] for c in colors)
	if colors and not doc.is_new():
		got = received_colors_by_dispatch(doc.name)
		sent = rules.color_totals(colors)
		_throw(["{} 已收回 {} 件，外发不能少于 {}".format(c, n, n) for c, n in got.items() if n > sent.get(c, 0)])
	received, received_cells, last = (0, {}, None) if doc.is_new() else received_by_dispatch(doc.name)
	transferred = 0 if doc.is_new() else transferred_by_dispatch(doc.name)
	_throw(rules.check_dispatch(int(doc.qty or 0), cells, received, received_cells, transferred))
	doc.transferred_qty = transferred
	doc.received_qty, doc.owed_qty, doc.receive_status = rules.dispatch_totals(int(doc.qty or 0), [received], transferred)
	doc.last_receipt_time = last


def guard_dispatch_delete(doc):
	if frappe.db.exists(RECEIPT, {"dispatch": doc.name}):
		frappe.throw(_("外发单 {0} 已有收货记录，不能删除。请先删除收货单。").format(doc.name))
	if frappe.db.exists(DISPATCH, {"source_dispatch": doc.name}):
		frappe.throw(_("外发单 {0} 已转发给别的组别，不能删除。请先取消转发的发货单。").format(doc.name))


def _require_receipt_signature(doc):
	"""签字收货：新收货单必须有收货人触屏签名；已保存的不能换签名。"""
	from frappe.utils import get_fullname

	from transit_warehouse.shipment import compact_signature

	if not doc.is_new():
		before = doc.get_doc_before_save()
		if before and (before.receiver_signature or "") != (doc.receiver_signature or ""):
			frappe.throw(_("收货签名不能修改"))
		return
	try:
		rules.check_signature(doc.receiver_signature)
	except ValueError:
		frappe.throw(_("请先签字再收货"))
	doc.receiver_signature = compact_signature(doc.receiver_signature)
	doc.signed_by = get_fullname(frappe.session.user)
	doc.signed_at = now_datetime()


def validate_receipt(doc):
	if not doc.dispatch:
		frappe.throw(_("请选择外发单"))
	_require_receipt_signature(doc)
	# lock the dispatch row so two people receiving at once can't exceed 欠数
	frappe.db.sql("SELECT name FROM `tabTransit Dispatch` WHERE name=%s FOR UPDATE", doc.dispatch)
	dispatch = frappe.get_doc(DISPATCH, doc.dispatch)
	for field in ("production_order", "style_no", "customer", "stage", "work_group", "work_process"):
		doc.set(field, dispatch.get(field))
	if not doc.receipt_time:
		doc.receipt_time = now_datetime()
	cells = _cells(doc)
	_set_cells(doc, cells)
	if cells:
		doc.qty = sum(cells.values())
	colors = rules.color_totals(_colors(doc))
	if colors and not cells:
		doc.qty = sum(colors.values())
	exclude = None if doc.is_new() else doc.name
	_throw(rules.check_color_receipt(
		rules.color_totals([c.as_dict() for c in dispatch.get("colors") or []]),
		received_colors_by_dispatch(dispatch.name, exclude_receipt=exclude), colors, int(doc.qty or 0),
	))
	received, received_cells, _last = received_by_dispatch(dispatch.name, exclude_receipt=exclude)
	# 转发给别的组别的部分由那张外发单收回，这里只能收「外发 − 转出」
	_throw(rules.check_receipt(
		int(dispatch.qty or 0) - transferred_by_dispatch(dispatch.name), _cells(dispatch), received, received_cells, int(doc.qty or 0), cells,
	))


def refresh_dispatch(dispatch_name, exclude_receipt=None):
	if not frappe.db.exists(DISPATCH, dispatch_name):
		return
	qty = int(frappe.db.get_value(DISPATCH, dispatch_name, "qty") or 0)
	received, _cells_, last = received_by_dispatch(dispatch_name, exclude_receipt=exclude_receipt)
	transferred = transferred_by_dispatch(dispatch_name)
	received, owed, status = rules.dispatch_totals(qty, [received], transferred)
	frappe.db.set_value(DISPATCH, dispatch_name, {
		"transferred_qty": transferred,
		"received_qty": received,
		"owed_qty": owed,
		"receive_status": status,
		"last_receipt_time": last,
	}, update_modified=False)


def sign_piece_arrival(doc):
	"""收片单提交前必须有收片人触屏签名；签字人 / 签字时间 由后台填。"""
	from frappe.utils import get_fullname

	from transit_warehouse.shipment import compact_signature

	try:
		rules.check_signature(doc.receiver_signature)
	except ValueError:
		frappe.throw(_("请先签字再提交收片"))
	doc.receiver_signature = compact_signature(doc.receiver_signature)
	doc.signed_by = get_fullname(frappe.session.user)
	doc.signed_at = now_datetime()


def validate_piece_arrival(doc):
	"""收片单（国内来片）：款号来自生产单，明细 组别 / 类型 / 颜色 / 件数，合计件数。"""
	if not doc.production_order:
		frappe.throw(_("请选择款号"))
	info = order_info(doc.production_order)
	doc.style_no = info["style_no"]
	doc.customer = info["customer"]
	try:
		rows = rules.normalize_piece_lines([
			{"work_group": r.work_group, "piece_type": r.piece_type, "color_name": r.color_name, "qty": r.qty}
			for r in doc.get("items") or []
		])
	except ValueError as exc:
		frappe.throw(str(exc))
	doc.set("items", rows)
	doc.total_qty = sum(r["qty"] for r in rows)
	if not doc.arrival_time:
		doc.arrival_time = now_datetime()
