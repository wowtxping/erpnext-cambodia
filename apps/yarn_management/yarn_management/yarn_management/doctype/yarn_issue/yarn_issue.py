"""Controller and APIs for Yarn Issue (two-stage dual signatures & stock deduction)."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document

from yarn_management.domain.constants import (
	DEFAULT_WORK_GROUP,
	ISSUE_CANCELLED,
	ISSUE_DRAFT,
	ISSUE_SIGNED,
	ISSUE_WAIT_SIGN,
	QC_APPROVED_STATUSES,
	VALID_WORK_GROUPS,
)
from yarn_management.domain.workflow import can_yarn_supervise, can_yarn_workshop, validate_yarn_issue, yarn_record_belongs_to
from yarn_management.yarn_management.utils import fetch_po_snapshot, get_shared_yarn_records


class YarnIssue(Document):
	def validate(self):
		if self.production_order:
			snap = fetch_po_snapshot(self.production_order)
			for key in ("style_no", "customer", "factory", "order_qty"):
				self.set(key, snap.get(key))

		prev = self.get_doc_before_save() if not self.is_new() else None
		allow_transition = self.flags.get("allow_workflow_transition") or self.flags.get("allow_issue_transition")
		if not allow_transition:
			if prev and prev.issue_status in (ISSUE_WAIT_SIGN, ISSUE_SIGNED, ISSUE_CANCELLED):
				if "System Manager" not in set(frappe.get_roles()):
					frappe.throw(_("该领纱单已提交、已签收或已取消，不能直接修改"), frappe.PermissionError)
			if (not prev or prev.issue_status != ISSUE_SIGNED) and self.issue_status == ISSUE_SIGNED:
				frappe.throw(_("请通过收货人签名流程完成签收"), frappe.PermissionError)
			if (not prev or prev.issue_status != ISSUE_WAIT_SIGN) and self.issue_status == ISSUE_WAIT_SIGN:
				frappe.throw(_("请通过主管签名提交流程变更领纱单状态"), frappe.PermissionError)

		wg = (self.work_group or "").strip() or DEFAULT_WORK_GROUP
		if wg not in VALID_WORK_GROUPS:
			frappe.throw(_("无效的领纱组别: {0}").format(wg))
		self.work_group = wg

		seen_records: set[str] = set()
		for row in self.items or []:
			if row.yarn_record:
				if row.yarn_record in seen_records:
					frappe.throw(_("出库明细中存在重复的纱线记录: {0}").format(row.yarn_record))
				seen_records.add(row.yarn_record)
				rec = frappe.db.get_value(
					"Yarn Record",
					row.yarn_record,
					["composition_summary", "color_name", "dye_lot", "yarn_count", "shelf_location", "current_stock_bags", "current_stock_weight_kg", "production_order", "is_shared", "customer"],
					as_dict=True,
				)
				if rec:
					if self.production_order and not yarn_record_belongs_to(rec, self.production_order, self.customer):
						frappe.throw(_("纱线记录 {0} 不属于生产单 {1}").format(row.yarn_record, self.production_order))
					row.composition_summary = rec.get("composition_summary") or ""
					row.color_name = rec.get("color_name") or ""
					row.dye_lot = rec.get("dye_lot") or ""
					row.yarn_count = rec.get("yarn_count") or ""
					row.shelf_location = rec.get("shelf_location") or ""
					row.available_bags = int(rec.get("current_stock_bags") or 0)
					row.available_weight_kg = round(float(rec.get("current_stock_weight_kg") or 0.0), 2)

		if not self.issue_status:
			self.issue_status = ISSUE_DRAFT


@frappe.whitelist()
def get_issuable_yarn_records(production_order: str) -> list[dict]:
	frappe.has_permission("Production Order", "read", production_order, throw=True)
	frappe.has_permission("Yarn Record", "read", throw=True)
	stock_filters = {
		"is_stocked": 1,
		"is_closed": 0,
		"qc_status": ["in", list(QC_APPROVED_STATUSES)],
		"current_stock_weight_kg": [">", 0],
	}
	fields = [
		"name",
		"composition_summary",
		"color_name",
		"dye_lot",
		"yarn_count",
		"shelf_location",
		"current_stock_bags",
		"current_stock_weight_kg",
		"qc_status",
	]
	own = frappe.get_all(
		"Yarn Record",
		filters={**stock_filters, "production_order": production_order},
		fields=fields,
		order_by="creation asc",
		limit_page_length=200,
	)
	return own + get_shared_yarn_records(production_order, stock_filters, fields)


@frappe.whitelist()
def submit_yarn_issue(name: str, signature_url: str, signer_name: str = "") -> dict:
	doc = frappe.get_doc("Yarn Issue", name)
	doc.check_permission("write")

	if not can_yarn_supervise(frappe.get_roles()):
		frappe.throw(_("仅纱线仓库主管可提交出库单"), frappe.PermissionError)

	sig = (signature_url or "").strip()
	if not sig:
		frappe.throw(_("纱线主管提交出库必须签名"))

	doc = frappe.get_doc("Yarn Issue", name, for_update=True)
	if doc.issue_status != ISSUE_DRAFT:
		frappe.throw(_("当前状态为【{0}】，不可重复提交").format(doc.issue_status))
	if not (doc.items or []):
		frappe.throw(_("请至少添加一项出库纱线"))

	rec_names: list[str] = []
	seen_records: set[str] = set()
	for row in doc.items:
		if not row.yarn_record:
			frappe.throw(_("出库明细中的纱线记录不能为空"))
		if row.yarn_record in seen_records:
			frappe.throw(_("出库明细中存在重复的纱线记录: {0}").format(row.yarn_record))
		seen_records.add(row.yarn_record)
		rec_names.append(row.yarn_record)

	records_by_name = {
		rec_name: frappe.get_doc("Yarn Record", rec_name, for_update=True)
		for rec_name in sorted(rec_names)
	}

	for row in doc.items:
		rec = records_by_name[row.yarn_record]
		if not int(rec.is_stocked or 0):
			frappe.throw(_("{0}（{1}）尚未入库，不能出库").format(rec.composition_summary, rec.name))
		if rec.qc_status not in QC_APPROVED_STATUSES:
			frappe.throw(_("{0}（{1}）质检未通过，不能出库").format(rec.composition_summary, rec.name))
		if int(rec.is_closed or 0):
			frappe.throw(_("{0}（{1}）已结案，不能出库").format(rec.composition_summary, rec.name))
		try:
			val = validate_yarn_issue(
				row.issue_weight_kg,
				rec.current_stock_weight_kg,
				row.issue_bags,
				rec.current_stock_bags,
			)
		except ValueError as exc:
			frappe.throw(f"{rec.composition_summary}（{rec.dye_lot}）：{exc}")
		row.issue_weight_kg = val["issue_weight_kg"]
		row.issue_bags = val["issue_bags"]
		row.available_weight_kg = round(float(rec.current_stock_weight_kg or 0.0), 2)
		row.available_bags = int(rec.current_stock_bags or 0)

	doc.supervisor_signature = sig
	doc.supervisor_signed_by = frappe.session.user
	doc.supervisor_signed_by_name = (signer_name or "").strip() or frappe.utils.get_fullname(frappe.session.user)
	doc.supervisor_signed_on = frappe.utils.now_datetime()
	doc.issue_status = ISSUE_WAIT_SIGN
	doc.flags.allow_workflow_transition = True
	doc.flags.allow_issue_transition = True
	doc.save()
	return doc.as_dict()


@frappe.whitelist()
def sign_receive_yarn_issue(name: str, signature_url: str, receiver_name: str = "") -> dict:
	doc = frappe.get_doc("Yarn Issue", name)
	doc.check_permission("write")

	if not can_yarn_workshop(frappe.get_roles()):
		frappe.throw(_("仅车间领纱人员或纱线仓库主管可执行签收"), frappe.PermissionError)

	sig = (signature_url or "").strip()
	if not sig:
		frappe.throw(_("收货人签收必须完成签名"))

	doc = frappe.get_doc("Yarn Issue", name, for_update=True)
	if doc.issue_status != ISSUE_WAIT_SIGN:
		frappe.throw(_("仅【待签收】状态的领纱单可执行签收"))
	if not (doc.items or []):
		frappe.throw(_("出库明细不能为空"))

	rec_names: list[str] = []
	seen_records: set[str] = set()
	for row in doc.items:
		if not row.yarn_record:
			frappe.throw(_("出库明细中的纱线记录不能为空"))
		if row.yarn_record in seen_records:
			frappe.throw(_("出库明细中存在重复的纱线记录: {0}").format(row.yarn_record))
		seen_records.add(row.yarn_record)
		rec_names.append(row.yarn_record)

	records_by_name = {
		rec_name: frappe.get_doc("Yarn Record", rec_name, for_update=True)
		for rec_name in sorted(rec_names)
	}

	to_update: list[tuple[Document, dict]] = []
	for row in doc.items:
		rec = records_by_name[row.yarn_record]
		if not int(rec.is_stocked or 0) or rec.qc_status not in QC_APPROVED_STATUSES or int(rec.is_closed or 0):
			frappe.throw(_("{0}（{1}）当前状态不允许出库").format(rec.composition_summary, rec.name))
		try:
			val = validate_yarn_issue(
				row.issue_weight_kg,
				rec.current_stock_weight_kg,
				row.issue_bags,
				rec.current_stock_bags,
			)
		except ValueError as exc:
			frappe.throw(f"{rec.composition_summary}（{rec.dye_lot}）：{exc}")
		to_update.append((rec, val))

	for rec, val in to_update:
		rec.issued_weight_kg = round(float(rec.issued_weight_kg or 0.0) + val["issue_weight_kg"], 2)
		rec.issued_bags = int(rec.issued_bags or 0) + val["issue_bags"]
		rec.flags.allow_system_sync = True
		rec.save(ignore_permissions=True)

	doc.receiver_name = (receiver_name or "").strip() or doc.receiver_name or frappe.utils.get_fullname(frappe.session.user)
	doc.receiver_signature = sig
	doc.receiver_signed_by = frappe.session.user
	doc.receiver_signed_on = frappe.utils.now_datetime()
	doc.issue_status = ISSUE_SIGNED
	doc.flags.allow_workflow_transition = True
	doc.flags.allow_issue_transition = True
	doc.save()
	return doc.as_dict()
