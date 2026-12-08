"""Controller and APIs for Accessory Issue.

Flow: 草稿 -> 仓库主管签字出库（立即扣减库存）-> 在途 -> 收货人签字签收 -> 已签收.
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document

from accessories_management.accessories_management.utils import fetch_po_snapshot
from accessories_management.domain.constants import (
	DEFAULT_WORK_GROUP,
	ISSUE_CANCELLED,
	ISSUE_DRAFT,
	ISSUE_IN_TRANSIT,
	ISSUE_SIGNED,
	QC_APPROVED_STATUSES,
	VALID_WORK_GROUPS,
)
from accessories_management.domain.workflow import can_supervise, can_workshop, validate_issue_qty


class AccessoryIssue(Document):
	def validate(self):
		if self.production_order:
			snap = fetch_po_snapshot(self.production_order)
			for key in ("style_no", "customer", "factory", "order_qty"):
				self.set(key, snap.get(key))

		prev = self.get_doc_before_save() if not self.is_new() else None
		allow_transition = bool(self.flags.get("allow_workflow_transition"))
		if not allow_transition:
			status = self.issue_status or ISSUE_DRAFT
			if status == ISSUE_SIGNED and (not prev or prev.issue_status != ISSUE_SIGNED):
				frappe.throw(_("请通过收货签收流程变更出库单状态"), frappe.PermissionError)
			if status == ISSUE_IN_TRANSIT and (not prev or prev.issue_status != ISSUE_IN_TRANSIT):
				frappe.throw(_("请通过仓库主管签字出库变更出库单状态"), frappe.PermissionError)
			if prev and prev.issue_status in (ISSUE_IN_TRANSIT, ISSUE_SIGNED, ISSUE_CANCELLED):
				if prev.issue_status == ISSUE_IN_TRANSIT or "System Manager" not in set(frappe.get_roles()):
					frappe.throw(_("该出库单已出库在途、已签收或已取消，不能直接修改"), frappe.PermissionError)

		wg = (self.work_group or "").strip() or DEFAULT_WORK_GROUP
		if wg not in VALID_WORK_GROUPS:
			frappe.throw(_("无效的领料组别: {0}").format(wg))
		self.work_group = wg

		seen_records: set[str] = set()
		for row in self.items or []:
			if row.accessory_record:
				if row.accessory_record in seen_records:
					frappe.throw(_("出库明细中存在重复辅料记录：{0}").format(row.accessory_record))
				seen_records.add(row.accessory_record)
				rec = frappe.db.get_value(
					"Accessory Record",
					row.accessory_record,
					["accessory_type", "shelf_location", "current_stock_qty", "uom", "production_order"],
					as_dict=True,
				)
				if rec:
					if self.production_order and rec.get("production_order") != self.production_order:
						frappe.throw(_("辅料记录 {0} 不属于生产单 {1}").format(row.accessory_record, self.production_order))
					row.accessory_type = rec.get("accessory_type") or ""
					row.shelf_location = rec.get("shelf_location") or ""
					row.available_qty = int(rec.get("current_stock_qty") or 0)
					row.uom = rec.get("uom") or "PCS"

		if not self.issue_status:
			self.issue_status = ISSUE_DRAFT


@frappe.whitelist()
def get_issuable_records(production_order: str) -> list[dict]:
	frappe.has_permission("Production Order", "read", production_order, throw=True)
	frappe.has_permission("Accessory Record", "read", throw=True)
	return frappe.get_all(
		"Accessory Record",
		filters={
			"production_order": production_order,
			"is_stocked": 1,
			"is_closed": 0,
			"qc_status": ["in", list(QC_APPROVED_STATUSES)],
			"current_stock_qty": [">", 0],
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
			"qc_status",
		],
		order_by="creation asc",
		limit_page_length=200,
	)


def _lock_issue_and_records(name: str) -> Document:
	frappe.db.sql("SELECT name FROM `tabAccessory Issue` WHERE name = %s FOR UPDATE", (name,))
	doc = frappe.get_doc("Accessory Issue", name)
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
def submit_issue(name: str, signature_url: str, signer_name: str = "") -> dict:
	if not can_supervise(frappe.get_roles()):
		frappe.throw(_("仅辅料仓库主管可提交出库单"), frappe.PermissionError)

	sig = (signature_url or "").strip()
	if not sig:
		frappe.throw(_("仓库主管提交出库必须签名"))

	doc = _lock_issue_and_records(name)
	if doc.issue_status != ISSUE_DRAFT:
		frappe.throw(_("当前状态为【{0}】，不可重复提交").format(doc.issue_status))
	if not (doc.items or []):
		frappe.throw(_("请至少添加一项出库辅料"))

	_deduct_stock(doc)

	doc.supervisor_signature = sig
	doc.supervisor_signed_by = frappe.session.user
	doc.supervisor_signed_by_name = (signer_name or "").strip() or frappe.utils.get_fullname(frappe.session.user)
	doc.supervisor_signed_on = frappe.utils.now_datetime()
	doc.issue_status = ISSUE_IN_TRANSIT
	doc.flags.allow_workflow_transition = True
	doc.save()
	return doc.as_dict()


def _deduct_stock(doc: Document) -> None:
	"""Check every row against live stock, then add issue_qty to each record's issued_qty.

	Caller must hold the row locks from _lock_issue_and_records. All rows are checked
	before any record is written, so one short row leaves stock untouched.
	"""
	records_to_update: list[tuple[Document, int]] = []
	for row in doc.items or []:
		rec = frappe.get_doc("Accessory Record", row.accessory_record)
		if not int(rec.is_stocked or 0):
			frappe.throw(_("{0}（{1}）尚未入库，不能出库").format(rec.accessory_type, rec.name))
		if rec.qc_status not in QC_APPROVED_STATUSES:
			frappe.throw(_("{0}（{1}）质检未通过，不能出库").format(rec.accessory_type, rec.name))
		if int(rec.is_closed or 0):
			frappe.throw(_("{0}（{1}）已结案，不能出库").format(rec.accessory_type, rec.name))
		try:
			qty = validate_issue_qty(row.issue_qty, rec.current_stock_qty)
		except ValueError as exc:
			frappe.throw(f"{rec.accessory_type}（{rec.name}）：{exc}")
		row.issue_qty = qty
		row.available_qty = int(rec.current_stock_qty or 0)
		records_to_update.append((rec, qty))

	for rec, qty in records_to_update:
		rec.issued_qty = int(rec.issued_qty or 0) + qty
		rec.flags.allow_system_sync = True
		rec.save(ignore_permissions=True)

	doc.stock_deducted = 1


@frappe.whitelist()
def sign_receive_issue(name: str, signature_url: str, receiver_name: str = "") -> dict:
	if not can_workshop(frappe.get_roles()):
		frappe.throw(_("仅车间领料人员或仓库主管可执行签收"), frappe.PermissionError)

	sig = (signature_url or "").strip()
	if not sig:
		frappe.throw(_("收货人签收必须完成签名"))

	doc = _lock_issue_and_records(name)
	if doc.issue_status != ISSUE_IN_TRANSIT:
		frappe.throw(_("仅【在途】状态的出库单可执行收货签收"))

	# Stock left the warehouse at 出库. Only notes migrated from the old 待签收 flow
	# whose stock could not be deducted at migration time still deduct here.
	if not int(doc.get("stock_deducted") or 0):
		_deduct_stock(doc)

	doc.receiver_name = (receiver_name or "").strip() or doc.receiver_name or frappe.utils.get_fullname(frappe.session.user)
	doc.receiver_signature = sig
	doc.receiver_signed_by = frappe.session.user
	doc.receiver_signed_on = frappe.utils.now_datetime()
	doc.issue_status = ISSUE_SIGNED
	doc.flags.allow_workflow_transition = True
	doc.save()
	return doc.as_dict()
