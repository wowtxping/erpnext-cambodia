"""发货单：草稿 → 签名确认发货（提交）= 在途 → 分厂收货员登录 App 签收（factory.py）= 已签收。

确认发货后单据锁定，外发单按行生成；只有经理（Transit Warehouse Manager / System Manager）能取消。
一次性链接 / 二维码免登录签收已停用（v1.3.41）：不再生成令牌，没有免登录接口。
"""

import base64
import io
import json

import frappe
from frappe import _
from frappe.utils import get_fullname, now_datetime
from frappe.utils.password import delete_all_passwords_for

from transit_warehouse import service
from transit_warehouse.domain import rules

SHIPMENT = "Transit Shipment"
MANAGER_ROLES = (rules.ROLE_MANAGER, "System Manager")


def is_manager():
	return any(role in frappe.get_roles() for role in MANAGER_ROLES)


def validate_shipment(doc):
	doc.work_group = (doc.work_group or "").strip()
	if doc.stage not in rules.STAGES:
		frappe.throw(_("请选择类别：织机、缝盘或后整"))
	if not rules.is_valid_group(doc.stage, doc.work_group):
		frappe.throw(_("组别 {0} 不在{1}组别里").format(doc.work_group, doc.stage))
	if not doc.dispatch_time:
		doc.dispatch_time = now_datetime()
	if not doc.items:
		frappe.throw(_("请至少填写一行"))
	total = 0
	for row in doc.items:
		info = service.order_info(row.production_order)
		row.style_no = info["style_no"]
		row.order_qty = info["qty"]
		if not row.work_process:
			frappe.throw(_("第 {0} 行：请选择工序").format(row.idx))
		process_stage = frappe.db.get_value(service.PROCESS, row.work_process, "stage")
		if process_stage and process_stage != doc.stage:
			frappe.throw(_("第 {0} 行：工序 {1} 属于{2}，不能用在{3}").format(row.idx, row.work_process, process_stage, doc.stage))
		color_errors, colors = rules.color_lines(row.get("color_lines") or [])
		if color_errors:
			frappe.throw(_("第 {0} 款").format(row.idx) + "<br>".join(frappe.utils.escape_html(e) for e in color_errors))
		if colors:
			# 分了颜色：外发数量 = 各颜色件数合计
			row.qty = sum(c["qty"] for c in colors)
		row.color_lines = json.dumps(colors, ensure_ascii=False) if colors else None
		row.color_summary = rules.color_summary(colors)
		if int(row.qty or 0) <= 0:
			frappe.throw(_("第 {0} 行：请填写外发数量").format(row.idx))
		total += int(row.qty)
	doc.total_qty = total
	from transit_warehouse import factory

	doc.factory = factory.factory_for(doc.stage, doc.work_group)
	try:
		photos = rules.clean_photos([doc.get("photo_1"), doc.get("photo_2")])
	except ValueError as exc:
		frappe.throw(str(exc))
	doc.photo_1, doc.photo_2 = (photos + ["", ""])[:2]
	for url in photos:
		_check_photo_owner(doc, url)
	if doc.docstatus == 0:
		doc.shipment_status = rules.SHIP_DRAFT


def _check_photo_owner(doc, url):
	"""照片只能用自己刚上传的文件（或已经挂在这张发货单上的），不能借别人私有文件的地址看图。"""
	if frappe.db.exists("File", {"file_url": url, "attached_to_doctype": SHIPMENT, "attached_to_name": doc.name}):
		return
	if not frappe.db.exists("File", {"file_url": url, "attached_to_name": ["is", "not set"], "owner": frappe.session.user}):
		frappe.throw(_("照片 {0} 不是你上传的，请重新上传").format(url))


def compact_signature(data):
	"""裁掉签名四周空白，缩到不超过 480×240，再压成 4 级灰度的 2 位 PNG。

	手机高清屏原图常有 1000px+、几十上百 KB；压完一般 2–4 KB（存库的 base64 约 3–5 KB）。
	"""
	try:
		from PIL import Image, ImageOps

		img = Image.open(io.BytesIO(base64.b64decode(data[len(rules.SIGNATURE_PREFIX):])))
		img.load()
		if img.mode in ("RGBA", "LA", "P"):
			img = img.convert("RGBA")
			bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
			bg.alpha_composite(img)
			img = bg
		gray = img.convert("L")
		ink = ImageOps.invert(gray).point(lambda v: 255 if v > 40 else 0)
		box, size = rules.signature_box(gray.width, gray.height, ink.getbbox())
		out = gray.crop(box)
		if out.size != size:
			out = out.resize(size, Image.LANCZOS)
		# 4 级灰度：笔画边缘还保留一点抗锯齿，体积是 256 级灰度的 1/3 左右
		out = out.point(rules.SIGNATURE_GRAY_LEVELS).quantize(colors=4, dither=Image.Dither.NONE)
		buf = io.BytesIO()
		out.save(buf, format="PNG", optimize=True, bits=2)
		compact = rules.SIGNATURE_PREFIX + base64.b64encode(buf.getvalue()).decode()
		return compact if (len(compact) < len(data) or out.size != img.size) else data
	except Exception:
		frappe.log_error(title="transit_warehouse: compact signature")
		return data


def before_submit(doc):
	try:
		rules.check_signature(doc.sender_signature)
	except ValueError as exc:
		frappe.throw(_("确认发货前请先签名：{0}").format(exc))
	doc.sender_signature = compact_signature(doc.sender_signature)
	doc.sender_name = get_fullname(frappe.session.user)
	doc.shipped_at = now_datetime()
	doc.shipment_status = rules.SHIP_IN_TRANSIT


def on_submit(doc):
	for row in doc.items:
		dispatch = frappe.get_doc({
			"doctype": service.DISPATCH,
			"production_order": row.production_order,
			"stage": doc.stage,
			"work_group": doc.work_group,
			"work_process": row.work_process,
			"dispatch_time": doc.dispatch_time,
			"qty": row.qty,
			"shipment": doc.name,
			"sign_status": rules.SHIP_IN_TRANSIT,
			"remarks": doc.remarks or "",
			# 组别转发：新外发单记住从哪张外发单 / 哪个组别转来
			"source_dispatch": row.get("source_dispatch") or None,
			"from_group": doc.from_group if doc.get("is_transfer") else "",
			"colors": rules.color_lines(row.get("color_lines") or [])[1],
		})
		dispatch.insert(ignore_permissions=True)
		row.db_set("dispatch", dispatch.name, update_modified=False)
	for name in _source_dispatches(doc):
		service.refresh_dispatch(name)


def _source_dispatches(doc):
	return sorted({row.get("source_dispatch") for row in doc.items if row.get("source_dispatch")})


def before_cancel(doc):
	if not is_manager():
		frappe.throw(_("发货单已确认发货，只有经理可以取消"), frappe.PermissionError)
	names = [row.dispatch for row in doc.items if row.dispatch]
	if names and frappe.db.exists(service.RECEIPT, {"dispatch": ["in", names]}):
		frappe.throw(_("这张发货单的外发单已有收货记录，不能取消。请先删除收货单。"))
	if names and frappe.db.exists(service.DISPATCH, {"source_dispatch": ["in", names]}):
		frappe.throw(_("这张发货单的货已被组别转发给别的组别，不能取消。请先取消转发的发货单。"))


def on_cancel(doc):
	frappe.flags.transit_allow_dispatch_edit = True
	try:
		for row in doc.items:
			if row.dispatch and frappe.db.exists(service.DISPATCH, row.dispatch):
				frappe.delete_doc(service.DISPATCH, row.dispatch, ignore_permissions=True, force=True)
	finally:
		frappe.flags.transit_allow_dispatch_edit = False
	for name in _source_dispatches(doc):
		service.refresh_dispatch(name)
	doc.db_set({"shipment_status": rules.SHIP_CANCELLED, "sign_expires": None, "sign_token_hash": None}, update_modified=False)
	delete_all_passwords_for(SHIPMENT, doc.name)


def status_info(name):
	"""发货弹窗确认发货后 / 点在途单时显示：状态、由哪个分厂签收。"""
	doc = frappe.get_doc(SHIPMENT, name)
	doc.check_permission("read")
	return {
		"name": doc.name, "status": doc.shipment_status, "stage": doc.stage, "work_group": doc.work_group,
		"total_qty": doc.total_qty, "factory": doc.factory, "receiver_name": doc.receiver_name,
		"package_count": doc.package_count or 0, "plate_no": doc.plate_no or "",
		"received_at": str(doc.received_at or "")[:16],
		"is_transfer": doc.get("is_transfer") or 0, "from_group": doc.get("from_group") or "",
		"photos": photo_list(doc),
	}


def photo_list(doc):
	return [u for u in (doc.get("photo_1"), doc.get("photo_2")) if u]


def finish_sign(doc, receiver_name, signature, method, user, factory_name=None):
	"""End of signing (caller holds the row lock and has checked status 在途)."""
	now = now_datetime()
	values = {
		"receiver_name": receiver_name, "receiver_signature": signature, "received_at": now,
		"shipment_status": rules.SHIP_SIGNED, "sign_expires": None, "sign_method": method, "received_by": user,
	}
	if factory_name:
		values["factory"] = factory_name
	doc.db_set(values, update_modified=True)
	delete_all_passwords_for(SHIPMENT, doc.name)
	for row in doc.items:
		if row.dispatch:
			frappe.db.set_value(service.DISPATCH, row.dispatch, "sign_status", rules.SHIP_SIGNED, update_modified=False)
	doc.add_comment("Info", _("外发签收：{0}（{1}）").format(receiver_name, method))
	return {"name": doc.name, "received_at": str(now)[:16], "receiver_name": receiver_name}
