import base64
import binascii
from io import BytesIO

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import format_datetime, get_datetime, now_datetime
from frappe.utils.pdf import get_pdf
from PIL import Image

DOCTYPE = "Quality Meeting"
TEMPLATES = {"产前会议": "knitwear_qc/templates/quality_meeting/pre_production.html"}
SIGNATURE_PREFIX = "data:image/jpeg;base64,"  # 旧版签名框：固定 480×360 JPEG
SIGNATURE_SIZE = (480, 360)
PNG_SIGNATURE_PREFIX = "data:image/png;base64,"  # 公用签名框：裁白边 ≤480×240，4 级灰度 PNG
MAX_SIGNATURE_LENGTH = 160_000
SNAPSHOT_FIELDS = ("meeting_datetime", "customer", "style_no", "style_description", "colours", "gauge", "sizes", "order_qty")
SIGNATURE_WRITE_TOKEN = object()
LEGACY_TYPES = ("产前会 Pre-Production Meeting", "其他会议 Other Meeting")


def _joined(values):
	return "，".join(dict.fromkeys(value.strip() for value in values if value and value.strip()))


def _order_snapshot(production_order):
	po = frappe.get_doc("Production Order", production_order)
	po.check_permission("read")
	details = po.get("size_detail") or []
	return {
		"customer": po.customer or "",
		"style_no": po.style_no or "",
		"style_description": po.styling or "",
		"colours": _joined(row.color_name or row.color_code for row in details),
		"gauge": po.gauge or "",
		"sizes": _joined(row.size for row in details) or po.size_breakdown or "",
		"order_qty": po.qty or 0,
	}


def _order_material(production_order):
	if not frappe.db.exists("DocType", "Yarn Record") or not frappe.has_permission("Yarn Record", "read"):
		return ""
	return _joined(frappe.get_list(
		"Yarn Record", filters={"production_order": production_order, "docstatus": ("<", 2)},
		pluck="composition_summary", order_by="creation asc",
	))


def _signature_values(row):
	signed_on = row.get("signed_on")
	return row.get("attendee_name"), row.get("signature_image"), get_datetime(signed_on) if signed_on else None


def _clean_signature(value):
	if isinstance(value, str) and value.startswith(PNG_SIGNATURE_PREFIX) and len(value) <= MAX_SIGNATURE_LENGTH:
		return _clean_png_signature(value)
	if not isinstance(value, str) or len(value) > MAX_SIGNATURE_LENGTH or not value.startswith(SIGNATURE_PREFIX):
		frappe.throw(_("请使用签名框完成触屏签名。"))
	try:
		encoded = value[len(SIGNATURE_PREFIX):]
		with Image.open(BytesIO(base64.b64decode(encoded, validate=True)), formats=["JPEG"]) as image:
			if image.size != SIGNATURE_SIZE:
				raise ValueError("Incorrect signature dimensions")
			image = image.convert("RGB")
			pixels = image.convert("L").histogram()
			if sum(pixels[:186]) < 25:
				frappe.throw(_("请先在签名框内签名。"))
			output = BytesIO()
			image.save(output, format="JPEG", quality=78)
	except (binascii.Error, ValueError, OSError, Image.DecompressionBombError):
		frappe.throw(_("签名图片无效，请重新签名。"))
	return SIGNATURE_PREFIX + base64.b64encode(output.getvalue()).decode("ascii")


def _clean_png_signature(value):
	"""公用签名框的 PNG：服务器再压成 2 位灰度 PNG（约 3 KB），并确认确实有笔迹。"""
	from knitwear_qc.signature_store import compact_png, decode_data_url

	try:
		compact = compact_png(decode_data_url(value))
		with Image.open(BytesIO(compact)) as image:
			if sum(image.convert("L").histogram()[:186]) < 25:
				frappe.throw(_("请先在签名框内签名。"))
	except (ValueError, OSError, Image.DecompressionBombError):
		frappe.throw(_("签名图片无效，请重新签名。"))
	return PNG_SIGNATURE_PREFIX + base64.b64encode(compact).decode("ascii")


class QualityMeeting(Document):
	def validate(self):
		if self.meeting_type not in TEMPLATES:
			frappe.throw(_("请选择有效的会议类型。"))
		previous = self.get_doc_before_save()
		if not previous:
			self.update(_order_snapshot(self.production_order))
			if not self.meeting_datetime:
				self.meeting_datetime = now_datetime()
		else:
			if self.production_order != previous.production_order or self.meeting_type != previous.meeting_type:
				frappe.throw(_("会议类型和生产单保存后不能修改。"))
			self.update({field: previous.get(field) for field in SNAPSHOT_FIELDS})

		options = frappe.get_meta("Quality Meeting Attendee").get_field("position").options.splitlines()
		by_position = {row.position: row for row in self.attendees}
		if len(by_position) != len(self.attendees) or any(position not in options for position in by_position):
			frappe.throw(_("同一参会职位只能选择一次，请检查名单。"))

		old_signatures = {
			row.position: _signature_values(row) for row in (previous.attendees if previous else [])
			if row.signature_image
		}
		for position, signature in old_signatures.items():
			if position not in by_position or _signature_values(by_position[position]) != signature:
				frappe.throw(_("已保存的签名不能删除或修改。"))
		for position, row in by_position.items():
			attendee_name, image, signed_on = _signature_values(row)
			if position in old_signatures or not (attendee_name or image or signed_on):
				continue
			if attendee_name or not (image and signed_on) or self.flags.get("meeting_signature_write") != (SIGNATURE_WRITE_TOKEN, position):
				frappe.throw(_("请用「添加签名」为参会人员签名。"))

	def before_submit(self):
		if not self.attendees:
			frappe.throw(_("请先设置参会人员。"))
		pending = [row.position for row in self.attendees if not row.signature_image]
		if pending:
			frappe.throw(_("以下职位还未签名：{0}").format("、".join(pending)))


def keep_legacy_meetings_in_history(doc, method=None):
	if doc.get("record_type") in LEGACY_TYPES:
		previous = doc.get_doc_before_save()
		if not previous or previous.get("record_type") not in LEGACY_TYPES:
			frappe.throw(_("请从「质量会议」添加新会议。"))


@frappe.whitelist()
def draft_details(production_order: str):
	if not frappe.has_permission(DOCTYPE, "create"):
		frappe.throw(_("没有新建质量会议的权限。"), frappe.PermissionError)
	return {
		**_order_snapshot(production_order),
		"production_order": production_order,
		"material": _order_material(production_order),
		"meeting_datetime": now_datetime(),
		"meeting_types": list(TEMPLATES),
	}


@frappe.whitelist(methods=["POST"])
def sign_attendee(name: str, position: str, signature: str):
	doc = frappe.get_doc(DOCTYPE, name, for_update=True)
	doc.check_permission("write")
	if doc.docstatus != 0:
		frappe.throw(_("只有草稿会议可以添加签名。"))
	row = next((row for row in doc.attendees if row.position == position), None)
	if not row:
		frappe.throw(_("该职位不在此会议的参会名单中。"))
	clean = _clean_signature(signature)
	if row.signature_image:
		if row.signature_image == clean:
			return
		frappe.throw(_("该职位已经签名。"))
	row.update({"signature_image": clean, "signed_on": now_datetime()})
	doc.flags.meeting_signature_write = (SIGNATURE_WRITE_TOKEN, position)
	doc.save()
	# 返回整张单据，前端直接显示，不用再 reload 一次
	return doc.as_dict() if hasattr(doc, "as_dict") else None


@frappe.whitelist()
def download_pdf(name: str):
	doc = frappe.get_doc(DOCTYPE, name)
	doc.check_permission("read")
	if doc.docstatus != 1:
		frappe.throw(_("提交会议后才能导出 PDF。"))
	html = frappe.render_template(TEMPLATES[doc.meeting_type], {
		"doc": doc,
		"meeting_datetime": format_datetime(doc.meeting_datetime),
	})
	frappe.response.filename = f"{doc.name}.pdf"
	frappe.response.filecontent = get_pdf(html, {"page-size": "A4", "margin-top": "12mm", "margin-bottom": "12mm"})
	frappe.response.type = "pdf"
