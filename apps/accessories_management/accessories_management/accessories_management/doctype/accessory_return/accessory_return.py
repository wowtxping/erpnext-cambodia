"""Controller and APIs for Accessory Return (0-remnant allowed, brand protection closure)."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document

from accessories_management.accessories_management.doctype.accessory_record.accessory_record import (
	_validate_shelf_location,
)
from accessories_management.accessories_management.utils import fetch_po_snapshot
from accessories_management.domain.constants import (
	DEFAULT_WORK_GROUP,
	LIFE_CLOSED,
	RETURN_CANCELLED,
	RETURN_DONE,
	RETURN_DRAFT,
	RETURN_WAIT_SIGN,
	VALID_WORK_GROUPS,
)
from accessories_management.domain.workflow import can_supervise, can_workshop, validate_return_qty


class AccessoryReturn(Document):
	def validate(self):
		if self.production_order:
			snap = fetch_po_snapshot(self.production_order)
			for key in ("style_no", "customer", "factory", "order_qty"):
				self.set(key, snap.get(key))

		prev = self.get_doc_before_save() if not self.is_new() else None
		allow_transition = bool(self.flags.get("allow_workflow_transition"))
		if not allow_transition:
			if (self.return_status or RETURN_DRAFT) == RETURN_DONE and (not prev or prev.return_status != RETURN_DONE):
				frappe.throw(_("请通过仓库签收确认流程完成退仓"), frappe.PermissionError)
			if prev and prev.return_status in (RETURN_WAIT_SIGN, RETURN_DONE, RETURN_CANCELLED):
				if prev.return_status == RETURN_WAIT_SIGN or "System Manager" not in set(frappe.get_roles()):
					frappe.throw(_("该退仓单已提交、已确认完成或已取消，不能直接修改"), frappe.PermissionError)

		wg = (self.work_group or "").strip() or DEFAULT_WORK_GROUP
		if wg not in VALID_WORK_GROUPS:
			frappe.throw(_("无效的组别: {0}").format(wg))
		self.work_group = wg

		seen_records: set[str] = set()
		for row in self.items or []:
			if row.accessory_record:
				if row.accessory_record in seen_records:
					frappe.throw(_("退仓明细中存在重复辅料记录：{0}").format(row.accessory_record))
				seen_records.add(row.accessory_record)
				rec = frappe.db.get_value(
					"Accessory Record",
					row.accessory_record,
					["accessory_type", "shelf_location", "issued_qty", "uom", "production_order"],
					as_dict=True,
				)
				if rec:
					if self.production_order and rec.get("production_order") != self.production_order:
						frappe.throw(_("辅料记录 {0} 不属于生产单 {1}").format(row.accessory_record, self.production_order))
					row.accessory_type = rec.get("accessory_type") or ""
					if not row.shelf_location:
						row.shelf_location = rec.get("shelf_location") or ""
					row.issued_qty = int(rec.get("issued_qty") or 0)
					row.uom = rec.get("uom") or "PCS"

		if not self.return_status:
			self.return_status = RETURN_DRAFT


@frappe.whitelist()
def get_returnable_records(production_order: str) -> list[dict]:
	frappe.has_permission("Production Order", "read", production_order, throw=True)
	frappe.has_permission("Accessory Record", "read", throw=True)
	return frappe.get_all(
		"Accessory Record",
		filters={
			"production_order": production_order,
			"is_closed": 0,
			"issued_qty": [">", 0],
		},
		fields=[
			"name",
			"accessory_type",
			"spec_note",
			"batch_no",
			"shelf_location",
			"received_qty",
			"issued_qty",
			"returned_qty",
			"current_stock_qty",
			"uom",
		],
		order_by="creation asc",
		limit_page_length=200,
	)


def _lock_return_and_records(name: str) -> Document:
	frappe.db.sql("SELECT name FROM `tabAccessory Return` WHERE name = %s FOR UPDATE", (name,))
	doc = frappe.get_doc("Accessory Return", name)
	doc.check_permission("write")
	rec_names = sorted({row.accessory_record for row in (doc.items or []) if row.accessory_record})
	if rec_names:
		placeholders = ", ".join(["%s"] * len(rec_names))
		frappe.db.sql(
			f"SELECT name FROM `tabAccessory Record` WHERE name IN ({placeholders}) ORDER BY name FOR UPDATE",
			tuple(rec_names),
		)
	return doc


@frappe.whitelist()
def submit_return(name: str, signature_url: str, returner_name: str = "") -> dict:
	if not can_workshop(frappe.get_roles()):
		frappe.throw(_("仅车间人员或仓库主管可提交辅料退仓单"), frappe.PermissionError)

	sig = (signature_url or "").strip()
	if not sig:
		frappe.throw(_("退料人提交必须完成签名"))

	doc = _lock_return_and_records(name)
	if doc.return_status != RETURN_DRAFT:
		frappe.throw(_("当前状态为【{0}】，不可重复提交").format(doc.return_status))
	if not (doc.items or []):
		frappe.throw(_("请至少添加一项退仓辅料"))

	for row in doc.items:
		rec = frappe.get_doc("Accessory Record", row.accessory_record)
		if int(rec.is_closed or 0):
			frappe.throw(_("{0}（{1}）已结案，不可重复退回").format(rec.accessory_type, rec.name))
		try:
			qty = validate_return_qty(row.return_qty, rec.issued_qty, rec.returned_qty)
		except ValueError as exc:
			frappe.throw(f"{rec.accessory_type}（{rec.name}）：{exc}")
		row.return_qty = qty
		row.issued_qty = int(rec.issued_qty or 0)

	doc.returner_name = (returner_name or "").strip() or doc.returner_name or frappe.utils.get_fullname(frappe.session.user)
	doc.returner_signature = sig
	doc.returner_signed_by = frappe.session.user
	doc.returner_signed_on = frappe.utils.now_datetime()
	doc.return_status = RETURN_WAIT_SIGN
	doc.flags.allow_workflow_transition = True
	doc.save()
	return doc.as_dict()


@frappe.whitelist()
def confirm_return(name: str, signature_url: str, signer_name: str = "") -> dict:
	if not can_supervise(frappe.get_roles()):
		frappe.throw(_("仅辅料仓库主管可签收确认退仓"), frappe.PermissionError)

	sig = (signature_url or "").strip()
	if not sig:
		frappe.throw(_("仓库签收必须完成签名"))

	doc = _lock_return_and_records(name)
	if doc.return_status != RETURN_WAIT_SIGN:
		frappe.throw(_("仅【待仓库签收】状态的退仓单可执行签收确认"))

	now_dt = frappe.utils.now_datetime()
	close_flag = 1 if int(doc.close_accessories or 0) else 0

	to_update: list[tuple[Document, int, str]] = []
	for row in doc.items or []:
		rec = frappe.get_doc("Accessory Record", row.accessory_record)
		if int(rec.is_closed or 0):
			frappe.throw(_("{0}（{1}）已结案，不能重复签收退回").format(rec.accessory_type, rec.name))
		try:
			qty = validate_return_qty(row.return_qty, rec.issued_qty, rec.returned_qty)
		except ValueError as exc:
			frappe.throw(f"{rec.accessory_type}（{rec.name}）：{exc}")
		loc = (row.shelf_location or "").strip()
		if qty > 0 and loc:
			loc = _validate_shelf_location(loc)
		to_update.append((rec, qty, loc))

	for rec, qty, loc in to_update:
		rec.returned_qty = int(rec.returned_qty or 0) + qty
		if qty > 0 and loc:
			rec.shelf_location = loc
			rec.is_stocked = 1
		if close_flag:
			rec.is_closed = 1
			rec.closed_on = now_dt
			rec.lifecycle_status = LIFE_CLOSED
		rec.flags.allow_system_sync = True
		rec.save(ignore_permissions=True)

	doc.receiver_signature = sig
	doc.receiver_signed_by = frappe.session.user
	doc.receiver_signed_by_name = (signer_name or "").strip() or frappe.utils.get_fullname(frappe.session.user)
	doc.receiver_signed_on = now_dt
	doc.return_status = RETURN_DONE
	doc.flags.allow_workflow_transition = True
	doc.save()
	return doc.as_dict()
