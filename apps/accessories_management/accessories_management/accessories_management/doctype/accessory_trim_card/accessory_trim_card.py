"""Controller, photo sync, QA sign-off, and single-page A4 PDF export for Accessory Trim Card."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document

from accessories_management.accessories_management.utils import fetch_po_snapshot, file_url_to_data_uri
from accessories_management.domain.constants import (
	TRIM_CONFIRMED,
	TRIM_DRAFT,
	TRIM_NOT_CREATED,
	TRIM_RETURNED,
	TRIM_WAIT_QA,
)
from accessories_management.domain.workflow import can_qa, can_supervise


def _get_arrived_records_for_po(production_order: str) -> list[dict]:
	return frappe.get_all(
		"Accessory Record",
		filters={"production_order": production_order, "received_qty": [">", 0], "is_closed": 0},
		fields=["name", "accessory_type", "spec_note", "received_qty", "uom", "qc_status"],
		order_by="creation asc",
		limit_page_length=200,
	)


def _sync_records_trim_status(doc: "AccessoryTrimCard", trim_status: str) -> None:
	for row in doc.items or []:
		if row.accessory_record and frappe.db.exists("Accessory Record", row.accessory_record):
			rec = frappe.get_doc("Accessory Record", row.accessory_record)
			if trim_status != TRIM_CONFIRMED and (int(rec.is_stocked or 0) or int(rec.issued_qty or 0) > 0):
				continue
			rec.trim_card = doc.name
			rec.trim_card_status = trim_status
			rec.flags.allow_system_sync = True
			rec.save(ignore_permissions=True)


class AccessoryTrimCard(Document):
	def _has_non_manual_changes(self, prev) -> bool:
		for f in (
			"production_order",
			"card_status",
			"card_version",
			"supervisor_signature",
			"supervisor_signed_by",
			"supervisor_signed_by_name",
			"supervisor_signed_on",
			"qa_signature",
			"qa_signed_by",
			"qa_signed_by_name",
			"qa_signed_on",
			"qa_remarks",
			"return_reason",
			"remarks",
		):
			if (self.get(f) or "") != (prev.get(f) or ""):
				return True

		cur_items = self.items or []
		prev_items = prev.items or []
		if len(cur_items) != len(prev_items):
			return True
		for cur_row, prev_row in zip(cur_items, prev_items, strict=True):
			if (
				cur_row.name != prev_row.name
				or (cur_row.accessory_record or "") != (prev_row.accessory_record or "")
				or (cur_row.photo or "") != (prev_row.photo or "")
				or (cur_row.remarks or "") != (prev_row.remarks or "")
			):
				return True
		return False

	def before_insert(self):
		if self.production_order:
			existing = frappe.db.get_value(
				"Accessory Trim Card",
				{"production_order": self.production_order},
				"name",
			)
			if existing:
				frappe.throw(_("生产单 {0} 已存在辅料卡：{1}").format(self.production_order, existing))
			if not self.items:
				self._populate_missing_items()

	def validate(self):
		prev = self.get_doc_before_save() if not self.is_new() else None
		allow_transition = bool(self.flags.get("allow_workflow_transition"))
		if not allow_transition:
			if (self.card_status or TRIM_DRAFT) == TRIM_CONFIRMED and (
				not prev or prev.card_status != TRIM_CONFIRMED
			):
				frappe.throw(_("请通过 QA 签字确认流程变更辅料卡状态"), frappe.PermissionError)
			if prev and prev.card_status == TRIM_WAIT_QA:
				frappe.throw(_("辅料卡已提交，待 QA 审核期间不能直接修改"), frappe.PermissionError)
			if prev and prev.card_status == TRIM_CONFIRMED:
				if self._has_non_manual_changes(prev):
					frappe.throw(_("辅料卡已由 QA 确认，如需追加新到货辅料请点击【同步最新已收辅料】"), frappe.PermissionError)

		if self.production_order:
			snap = fetch_po_snapshot(self.production_order)
			for key in ("style_no", "customer", "factory", "order_qty", "route_process", "delivery_date"):
				self.set(key, snap.get(key))

		for row in self.items or []:
			if row.accessory_record and frappe.db.exists("Accessory Record", row.accessory_record):
				rec = frappe.db.get_value(
					"Accessory Record",
					row.accessory_record,
					["accessory_type", "spec_note", "received_qty", "uom", "qc_status"],
					as_dict=True,
				)
				if rec:
					row.accessory_type = rec.get("accessory_type") or ""
					row.spec_note = rec.get("spec_note") or ""
					row.received_qty = int(rec.get("received_qty") or 0)
					row.uom = rec.get("uom") or "PCS"
					row.qc_status = rec.get("qc_status") or ""

		if not self.card_status:
			self.card_status = TRIM_DRAFT
		if not self.card_version:
			self.card_version = 1

	def _populate_missing_items(self) -> int:
		existing_rec_ids = {row.accessory_record for row in (self.items or []) if row.accessory_record}
		added = 0
		for rec in _get_arrived_records_for_po(self.production_order):
			if rec["name"] in existing_rec_ids:
				continue
			self.append(
				"items",
				{
					"accessory_record": rec["name"],
					"accessory_type": rec.get("accessory_type") or "",
					"spec_note": rec.get("spec_note") or "",
					"received_qty": int(rec.get("received_qty") or 0),
					"uom": rec.get("uom") or "PCS",
					"qc_status": rec.get("qc_status") or "",
				},
			)
			added += 1
		return added


@frappe.whitelist()
def get_or_create_trim_card(production_order: str) -> str:
	frappe.has_permission("Production Order", "read", production_order, throw=True)
	frappe.has_permission("Accessory Trim Card", "read", throw=True)
	existing = frappe.db.get_value("Accessory Trim Card", {"production_order": production_order}, "name")
	if existing:
		return existing
	doc = frappe.get_doc(
		{
			"doctype": "Accessory Trim Card",
			"production_order": production_order,
		}
	)
	doc.insert()
	return doc.name


@frappe.whitelist()
def sync_trim_card_items(name: str) -> dict:
	doc = frappe.get_doc("Accessory Trim Card", name)
	doc.check_permission("write")
	if not can_supervise(frappe.get_roles()):
		frappe.throw(_("仅辅料仓库主管可同步已收辅料"), frappe.PermissionError)

	added = doc._populate_missing_items()
	if added > 0 and doc.card_status == TRIM_CONFIRMED:
		doc.card_version = int(doc.card_version or 1) + 1
		doc.card_status = TRIM_DRAFT
		doc.supervisor_signature = ""
		doc.supervisor_signed_by = ""
		doc.supervisor_signed_by_name = ""
		doc.supervisor_signed_on = None
		doc.qa_signature = ""
		doc.qa_signed_by = ""
		doc.qa_signed_by_name = ""
		doc.qa_signed_on = None
		doc.flags.allow_workflow_transition = True
		doc.save()
		_sync_records_trim_status(doc, TRIM_NOT_CREATED)
	elif added > 0:
		doc.flags.allow_workflow_transition = True
		doc.save()
	else:
		doc.flags.allow_workflow_transition = True
		doc.save()

	return {"doc": doc.as_dict(), "added": added}


@frappe.whitelist()
def save_item_photo(name: str, accessory_record: str, photo_url: str) -> dict:
	doc = frappe.get_doc("Accessory Trim Card", name)
	doc.check_permission("write")
	if not can_supervise(frappe.get_roles()):
		frappe.throw(_("仅辅料仓库主管可上传辅料卡照片"), frappe.PermissionError)
	if doc.card_status not in (TRIM_DRAFT, TRIM_RETURNED):
		frappe.throw(_("当前状态为【{0}】，不可修改照片").format(doc.card_status))

	hit = False
	for row in doc.items or []:
		if row.accessory_record == accessory_record:
			row.photo = (photo_url or "").strip()
			hit = True
			break
	if not hit:
		frappe.throw(_("未在辅料卡明细中找到记录 {0}").format(accessory_record))

	doc.flags.allow_workflow_transition = True
	doc.save()
	return doc.as_dict()


@frappe.whitelist()
def submit_trim_card(name: str, signature_url: str, signer_name: str = "") -> dict:
	doc = frappe.get_doc("Accessory Trim Card", name)
	doc.check_permission("write")
	if not can_supervise(frappe.get_roles()):
		frappe.throw(_("仅辅料仓库主管可提交辅料卡"), frappe.PermissionError)
	if doc.card_status not in (TRIM_DRAFT, TRIM_RETURNED):
		frappe.throw(_("当前状态为【{0}】，不可提交").format(doc.card_status))
	if not (doc.items or []):
		frappe.throw(_("辅料卡内暂无已到货辅料，请先接收辅料后再制卡"))

	missing_photos = [
		row.accessory_type or row.accessory_record
		for row in doc.items
		if not (row.photo or "").strip()
	]
	if missing_photos:
		frappe.throw(_("以下辅料尚未拍照，请全部拍完后再提交：{0}").format("、".join(missing_photos)))

	sig = (signature_url or "").strip()
	if not sig:
		frappe.throw(_("主管提交辅料卡必须先签名"))

	doc.supervisor_signature = sig
	doc.supervisor_signed_by = frappe.session.user
	doc.supervisor_signed_by_name = (signer_name or "").strip() or frappe.utils.get_fullname(frappe.session.user)
	doc.supervisor_signed_on = frappe.utils.now_datetime()
	doc.card_status = TRIM_WAIT_QA
	doc.return_reason = ""
	doc.flags.allow_workflow_transition = True
	doc.save()

	_sync_records_trim_status(doc, TRIM_WAIT_QA)
	return doc.as_dict()


@frappe.whitelist()
def qa_confirm_trim_card(
	name: str,
	action: str,
	signature_url: str = "",
	qa_remarks: str = "",
	signer_name: str = "",
) -> dict:
	doc = frappe.get_doc("Accessory Trim Card", name)
	doc.check_permission("write")
	if not can_qa(frappe.get_roles()):
		frappe.throw(_("仅 QA 审核人员或主管可执行辅料卡确认"), frappe.PermissionError)
	if doc.card_status != TRIM_WAIT_QA:
		frappe.throw(_("仅【待QA确认】状态的辅料卡可执行审核"))

	action = (action or "").strip()
	remarks = (qa_remarks or "").strip()

	if action == "退回":
		if not remarks:
			frappe.throw(_("退回重拍必须填写退回原因"))
		doc.card_status = TRIM_RETURNED
		doc.return_reason = remarks
		doc.qa_remarks = remarks
		doc.supervisor_signature = ""
		doc.supervisor_signed_by = ""
		doc.supervisor_signed_by_name = ""
		doc.supervisor_signed_on = None
		doc.qa_signature = ""
		doc.qa_signed_by = ""
		doc.qa_signed_by_name = ""
		doc.qa_signed_on = None
		doc.flags.allow_workflow_transition = True
		doc.save()
		_sync_records_trim_status(doc, TRIM_NOT_CREATED)
		return doc.as_dict()

	if action != "确认":
		frappe.throw(_("无效操作: {0}").format(action))

	sig = (signature_url or "").strip()
	if not sig:
		frappe.throw(_("QA 确认辅料卡必须先签名"))

	doc.qa_signature = sig
	doc.qa_signed_by = frappe.session.user
	doc.qa_signed_by_name = (signer_name or "").strip() or frappe.utils.get_fullname(frappe.session.user)
	doc.qa_signed_on = frappe.utils.now_datetime()
	doc.qa_remarks = remarks
	doc.card_status = TRIM_CONFIRMED
	doc.flags.allow_workflow_transition = True
	doc.save()

	_sync_records_trim_status(doc, TRIM_CONFIRMED)
	return doc.as_dict()


@frappe.whitelist()
def download_trim_card_pdf(name: str) -> None:
	"""Render single-page self-contained A4 PDF for Accessory Trim Card."""
	from frappe.utils.pdf import get_pdf

	doc = frappe.get_doc("Accessory Trim Card", name)
	doc.check_permission("read")

	img_map: dict[str, str] = {}
	for row in doc.items or []:
		if row.photo and row.photo not in img_map:
			img_map[row.photo] = file_url_to_data_uri(row.photo)
	for sig_url in (doc.supervisor_signature, doc.qa_signature):
		if sig_url and sig_url not in img_map:
			img_map[sig_url] = file_url_to_data_uri(sig_url)

	body_html = frappe.render_template(
		"accessories_management/accessories_management/print_format/accessory_trim_card_a4/accessory_trim_card_a4.html",
		{"doc": doc, "img_map": img_map},
	)
	full_html = (
		'<!DOCTYPE html><html><head><meta charset="utf-8">'
		f"<title>{frappe.utils.escape_html(doc.name)}</title>"
		f"</head><body>{body_html}</body></html>"
	)
	pdf_bytes = get_pdf(
		full_html,
		options={
			"page-size": "A4",
			"orientation": "Portrait",
			"margin-top": "8mm",
			"margin-right": "8mm",
			"margin-bottom": "8mm",
			"margin-left": "8mm",
			"encoding": "UTF-8",
		},
	)
	frappe.local.response.filename = f"{doc.name}.pdf"
	frappe.local.response.filecontent = pdf_bytes
	frappe.local.response.type = "pdf"
