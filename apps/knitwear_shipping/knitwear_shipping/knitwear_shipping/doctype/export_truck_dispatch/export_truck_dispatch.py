"""Truck dispatch signing, warehouse completion, and freight follow-up."""

from __future__ import annotations

import json
from html import escape

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import get_datetime, now_datetime, nowdate

from knitwear_shipping.domain.dispatch_packing import packing_summary
from knitwear_shipping.domain.export_dispatch import (
	actual_quantities,
	iso_date,
	validate_signature,
	voucher_number,
	whole_number,
)


DOCTYPE = "Export Truck Dispatch"
SHIPPING = ("Shipping User", "Shipping Manager")
WAREHOUSE = "Export Warehouse"
FINANCE = "Export Finance"
_INTERNAL_TRANSITION = object()
_ACTUAL_FIELDS = ("shipped_on", "invoice_number", "invoice_received_on", "freight_paid_on")


def _require_role(*roles: str) -> None:
	if not set(frappe.get_roles()).intersection({*roles, "System Manager", "Administrator"}):
		frappe.throw(_("当前角色无权执行此操作。"), frappe.PermissionError)


def _validate(validator, *args, **kwargs):
	try:
		return validator(*args, **kwargs)
	except ValueError as exc:
		frappe.throw(str(exc))


def _order_defaults(production_order: str) -> dict:
	if not production_order:
		frappe.throw(_("请选择生产单。"))
	order = frappe.get_doc("Production Order", production_order, check_permission="read")
	return {
		"production_order": order.name,
		"style_no": order.get("style_no") or "",
		"customer": order.get("customer") or "",
		"export_po": order.get("po_no") or order.name,
		"planned_cartons": order.get("cartons") or 0,
		"planned_pieces": order.get("qty") or 0,
	}


class ExportTruckDispatch(Document):
	def validate(self) -> None:
		if self.flags.get("export_dispatch_transition") is _INTERNAL_TRANSITION:
			return
		_require_role(*SHIPPING)
		previous = self.get_doc_before_save()
		if previous and previous.status != "Draft":
			frappe.throw(_("已签发的派车单只能通过修订、出货或货代费操作更新。"), frappe.PermissionError)
		if (
			self.status not in (None, "", "Draft")
			or self.revisions
			or self.current_revision
			or self.voucher_number
			or any(self.get(field) for field in _ACTUAL_FIELDS)
		):
			frappe.throw(_("派车状态、凭据和实绩必须通过对应的业务操作记录。"), frappe.PermissionError)
		self.status = "Draft"
		self.carrier_name = (self.carrier_name or "").strip()
		self.carrier_email = (self.carrier_email or "").strip()
		if not self.carrier_name:
			frappe.throw(_("请填写卡车公司。"))
		self.dispatch_date = _validate(iso_date, self.dispatch_date, "派车日期")
		self.truck_count = _validate(whole_number, self.truck_count, "卡车数量", minimum=1)
		if not self.lines:
			frappe.throw(_("请至少添加一行出货计划。"))

		packing = _validate(packing_summary, [line.get("packing_groups_json") for line in self.lines])
		self.estimated_cbm = packing["total_cbm"]
		self.suggested_truck_count = packing["suggested_count"]
		self.truck_suggestion = packing["suggestion"]

		orders: dict[str, dict] = {}
		seen = set()
		for line, packed in zip(self.lines, packing["lines"]):
			if line.actual_cartons or line.actual_pieces:
				frappe.throw(_("实际出货数量只能由成品仓在出货确认时填写。"), frappe.PermissionError)
			if line.production_order not in orders:
				orders[line.production_order] = _order_defaults(line.production_order)
			defaults = orders[line.production_order]
			line.style_no = defaults["style_no"]
			line.customer = defaults["customer"]
			line.export_po = (line.export_po or "").strip() or defaults["export_po"]
			groups = packed["groups"]
			line.packing_groups_json = json.dumps(groups, ensure_ascii=False) if groups else ""
			line.packing_cbm = packed["cbm"]
			line.planned_cartons = (
				packed["cartons"] if groups else _validate(whole_number, line.planned_cartons, "预计箱数")
			)
			line.planned_pieces = _validate(whole_number, line.planned_pieces, "预计件数", minimum=1)
			key = (line.production_order, line.export_po)
			if key in seen:
				frappe.throw(_("同一生产单和出口 PO 在一张派车单中只能出现一次。"))
			seen.add(key)

	def on_trash(self) -> None:
		_require_role(*SHIPPING)
		if self.status != "Draft":
			frappe.throw(_("已签发的派车凭据须保留。"), frappe.PermissionError)


@frappe.whitelist(methods=["GET", "POST"])
def get_order_defaults(production_order: str) -> dict:
	_require_role(*SHIPPING)
	frappe.has_permission(DOCTYPE, "write", throw=True)
	return _order_defaults(production_order)


@frappe.whitelist(methods=["POST"])
def preview_packing(packing_lines) -> dict:
	_require_role(*SHIPPING)
	frappe.has_permission(DOCTYPE, "write", throw=True)
	return _validate(packing_summary, packing_lines)


def _edit_document(name: str, *roles: str) -> ExportTruckDispatch:
	_require_role(*roles)
	doc = frappe.get_doc(DOCTYPE, name, for_update=True)
	doc.check_permission("read")
	doc.check_permission("write")
	return doc


def _summary(doc: ExportTruckDispatch) -> dict:
	return {
		"name": doc.name,
		"status": doc.status,
		"voucher_number": doc.voucher_number,
		"current_revision": doc.current_revision or 0,
	}


def _save_transition(doc: ExportTruckDispatch) -> dict:
	doc.flags.export_dispatch_transition = _INTERNAL_TRANSITION
	try:
		doc.save()
	finally:
		doc.flags.pop("export_dispatch_transition", None)
	return _summary(doc)


def _new_revision(doc: ExportTruckDispatch, revision: int, truck_count: int, signature: str) -> None:
	signer = frappe.session.user
	signed_on = now_datetime()
	number = voucher_number(doc.name, revision)
	line_fields = ("production_order", "style_no", "customer", "export_po", "planned_cartons", "planned_pieces")
	snapshot = {
		"number": number,
		"dispatch_date": str(doc.dispatch_date),
		"carrier_name": doc.carrier_name,
		"truck_count": truck_count,
		"estimated_cbm": str(doc.get("estimated_cbm") or "0") if doc.get("truck_suggestion") else "",
		"signed_on": str(signed_on),
		"signed_name": frappe.get_cached_value("User", signer, "full_name") or _("船务人员"),
		"lines": [{field: line.get(field) for field in line_fields} for line in doc.lines],
	}
	doc.append("revisions", {
		"revision_no": revision,
		"voucher_number": number,
		"truck_count": truck_count,
		"signed_by": signer,
		"signed_on": signed_on,
		"signature_image": signature,
		"snapshot_json": json.dumps(snapshot, ensure_ascii=False),
	})
	doc.status = "Dispatched"
	doc.truck_count = truck_count
	doc.current_revision = revision
	doc.voucher_number = number


@frappe.whitelist(methods=["POST"])
def sign_dispatch(
	name: str, signature_image: str, truck_count=None, expected_revision=None, expected_modified=None
) -> dict:
	doc = _edit_document(name, *SHIPPING)
	if doc.status not in ("Draft", "Dispatched"):
		frappe.throw(_("已出货的凭据不能修订。"))
	signature = _validate(validate_signature, signature_image)
	expected = _validate(whole_number, expected_revision, "预期修订号")
	current = doc.current_revision or 0
	count = doc.truck_count if truck_count is None else _validate(whole_number, truck_count, "卡车数量", minimum=1)
	latest = doc.revisions[-1] if doc.revisions else None
	if (
		latest
		and expected == (current if current == 0 else current - 1)
		and latest.signed_by == frappe.session.user
		and latest.signature_image == signature
		and latest.truck_count == count
		and (truck_count is not None or current == 0)
	):
		return _summary(doc)
	if expected != current or (
		expected_modified and _validate(get_datetime, expected_modified) != get_datetime(doc.modified)
	):
		frappe.throw(_("派车单已被更新，请重新加载后签名。"), frappe.TimestampMismatchError)
	if doc.status == "Draft":
		if truck_count is not None and count != doc.truck_count:
			frappe.throw(_("请先保存草稿中的卡车数量，再签发原始凭据。"))
		doc.validate()
		_new_revision(doc, 0, doc.truck_count, signature)
	elif truck_count is None:
		frappe.throw(_("原始凭据已经签发，请重新加载后选择修订。"))
	elif count == doc.truck_count:
		return _summary(doc)
	else:
		_new_revision(doc, current + 1, count, signature)
	return _save_transition(doc)


@frappe.whitelist(methods=["POST"])
def record_shipment(name: str, shipped_on: str, quantities, expected_revision=None) -> dict:
	doc = _edit_document(name, WAREHOUSE)
	if doc.status not in ("Dispatched", "Shipped"):
		frappe.throw(_("请先签发派车凭据。"))
	if expected_revision is not None:
		revision = _validate(whole_number, expected_revision, "预期修订号")
		if revision != (doc.current_revision or 0):
			frappe.throw(_("派车凭据已修订，请重新加载后确认出货。"), frappe.TimestampMismatchError)
	shipment_date = _validate(iso_date, shipped_on, "实际出货日期")
	if shipment_date > _validate(iso_date, nowdate(), "系统日期"):
		frappe.throw(_("实际出货日期不能晚于今天。"))
	actuals = _validate(actual_quantities, quantities, [line.name for line in doc.lines])
	if doc.status == "Shipped":
		if str(doc.shipped_on) == str(shipment_date) and all(
			actuals[line.name] == (line.actual_cartons, line.actual_pieces) for line in doc.lines
		):
			return _summary(doc)
		frappe.throw(_("派车单已经确认出货。"))
	for line in doc.lines:
		line.actual_cartons, line.actual_pieces = actuals[line.name]
	doc.shipped_on = shipment_date
	doc.status = "Shipped"
	return _save_transition(doc)


@frappe.whitelist(methods=["POST"])
def record_freight(
	name: str, invoice_number=None, invoice_received_on=None, freight_paid_on=None, expected_modified=None
) -> dict:
	doc = _edit_document(name, FINANCE)
	if doc.status != "Shipped":
		frappe.throw(_("请在确认实际出货后更新货代费。"))
	had_existing = bool((doc.invoice_number or "").strip() or doc.invoice_received_on or doc.freight_paid_on)
	number = (doc.invoice_number or None) if invoice_number is None else (str(invoice_number).strip() or None)
	received_on = (
		doc.invoice_received_on if invoice_received_on is None else (str(invoice_received_on).strip() or None)
	)
	paid_on = doc.freight_paid_on if freight_paid_on is None else (str(freight_paid_on).strip() or None)
	if bool(number) != bool(received_on):
		frappe.throw(_("请同时填写货代发票号和收票日期。"))
	today = _validate(iso_date, nowdate(), "系统日期")
	if received_on:
		received_on = _validate(iso_date, received_on, "收票日期")
	if paid_on:
		paid_on = _validate(iso_date, paid_on, "付款日期")
	if (received_on and received_on > today) or (paid_on and paid_on > today):
		frappe.throw(_("收票或付款日期不能晚于今天。"))
	if not number and not paid_on and not had_existing:
		frappe.throw(_("请填写收票信息或付款日期。"))
	if ((number or ""), str(received_on or ""), str(paid_on or "")) == (
		(doc.invoice_number or ""), str(doc.invoice_received_on or ""), str(doc.freight_paid_on or "")
	):
		return _summary(doc)
	if expected_modified and _validate(get_datetime, expected_modified) != get_datetime(doc.modified):
		frappe.throw(_("货代费记录已更新，请重新加载后保存。"), frappe.TimestampMismatchError)
	doc.invoice_number, doc.invoice_received_on, doc.freight_paid_on = number, received_on, paid_on
	return _save_transition(doc)


@frappe.whitelist(methods=["GET"])
def download_voucher(name: str, revision_no=None) -> None:
	from frappe.utils.pdf import get_pdf

	_require_role(*SHIPPING, WAREHOUSE, FINANCE)
	doc = frappe.get_doc(DOCTYPE, name, check_permission="read")
	revision = (doc.current_revision or 0) if revision_no is None else _validate(whole_number, revision_no, "修订号")
	row = next((entry for entry in doc.revisions if entry.revision_no == revision), None)
	if row is None:
		frappe.throw(_("找不到该版本的签名凭据。"), frappe.DoesNotExistError)
	data = json.loads(row.snapshot_json)
	signature = _validate(validate_signature, row.signature_image)
	frappe.local.response.filename = f"{row.voucher_number}.pdf"
	frappe.local.response.filecontent = get_pdf(_voucher_html(data, signature), options={"page-size": "A4"})
	frappe.local.response.type = "download"


def _voucher_html(data: dict, signature: str) -> str:
	def text(value) -> str:
		return escape(str(value if value is not None else ""))

	lines = "".join(
		"<tr>" + "".join(f"<td>{text(line[key])}</td>" for key in (
			"customer", "export_po", "style_no", "planned_cartons", "planned_pieces"
		)) + "</tr>"
		for line in data["lines"]
	)
	volume_line = ""
	if data.get("estimated_cbm"):
		volume_line = f'<p>预计体积 / Estimated volume: {text(data["estimated_cbm"])} m³</p>'
	return f"""<!doctype html>
<html lang="zh"><head><meta charset="UTF-8">
<style>
body {{ font:12pt "Noto Sans CJK SC",sans-serif; color:#171717 }}
h1 {{ font-size:20pt }}
table {{ border-collapse:collapse; width:100%; table-layout:fixed }}
th,td {{ border:1px solid #777; padding:7px; word-wrap:break-word }}
thead {{ display:table-header-group }}
tr,.signature {{ page-break-inside:avoid }}
img {{ width:140px; height:auto }}
</style></head><body>
<h1>卡车派车凭据 / Truck dispatch voucher</h1>
<p>凭据编号 / Voucher: <strong>{text(data["number"])}</strong></p>
<p>派车日期 / Dispatch date: {text(data["dispatch_date"])}</p>
<p>卡车公司 / Carrier: {text(data["carrier_name"])}</p>
<p>卡车数量 / Trucks: <strong>{text(data["truck_count"])}</strong></p>
{volume_line}
<table><thead><tr><th>客户 / Customer</th><th>出口 PO</th><th>款号 / Style</th>
<th>预计箱数 / Cartons</th><th>预计件数 / Pieces</th></tr></thead><tbody>{lines}</tbody></table>
<div class="signature"><p>船务签名 / Signed by: {text(data["signed_name"])} · {text(data["signed_on"])}</p>
<img alt="Signature" src="{text(signature)}"></div></body></html>"""
