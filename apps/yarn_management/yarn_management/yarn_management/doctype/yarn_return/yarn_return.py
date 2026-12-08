"""Controller and APIs for Yarn Return (0-remnant allowed, mandatory closure flow)."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document

from yarn_management.domain.constants import (
	DEFAULT_WORK_GROUP,
	LIFE_CLOSED,
	RETURN_CANCELLED,
	RETURN_DONE,
	RETURN_DRAFT,
	RETURN_WAIT_SIGN,
	VALID_WORK_GROUPS,
)
from yarn_management.domain.workflow import can_yarn_supervise, can_yarn_workshop, validate_yarn_return, yarn_record_belongs_to
from yarn_management.yarn_management.doctype.yarn_record.yarn_record import _validate_shelf_location
from yarn_management.yarn_management.utils import fetch_po_snapshot, get_shared_yarn_records


class YarnReturn(Document):
	def validate(self):
		if self.production_order:
			snap = fetch_po_snapshot(self.production_order)
			for key in ("style_no", "customer", "factory", "order_qty"):
				self.set(key, snap.get(key))

		prev = self.get_doc_before_save() if not self.is_new() else None
		allow_transition = self.flags.get("allow_workflow_transition") or self.flags.get("allow_return_transition")
		if not allow_transition:
			if prev and prev.return_status in (RETURN_WAIT_SIGN, RETURN_DONE, RETURN_CANCELLED):
				if "System Manager" not in set(frappe.get_roles()):
					frappe.throw(_("该退纱单已提交、已完成或已取消，不能直接修改"), frappe.PermissionError)
			if (not prev or prev.return_status != RETURN_DONE) and self.return_status == RETURN_DONE:
				frappe.throw(_("请通过仓库签收流程完成退纱"), frappe.PermissionError)
			if (not prev or prev.return_status != RETURN_WAIT_SIGN) and self.return_status == RETURN_WAIT_SIGN:
				frappe.throw(_("请通过退纱人签名提交流程变更退纱单状态"), frappe.PermissionError)

		wg = (self.work_group or "").strip() or DEFAULT_WORK_GROUP
		if wg not in VALID_WORK_GROUPS:
			frappe.throw(_("无效的组别: {0}").format(wg))
		self.work_group = wg

		seen_records: set[str] = set()
		for row in self.items or []:
			if row.yarn_record:
				if row.yarn_record in seen_records:
					frappe.throw(_("退纱明细中存在重复的纱线记录: {0}").format(row.yarn_record))
				seen_records.add(row.yarn_record)
				rec = frappe.db.get_value(
					"Yarn Record",
					row.yarn_record,
					["composition_summary", "color_name", "dye_lot", "shelf_location", "issued_bags", "issued_weight_kg", "production_order", "is_shared", "customer"],
					as_dict=True,
				)
				if rec:
					if self.production_order and not yarn_record_belongs_to(rec, self.production_order, self.customer):
						frappe.throw(_("纱线记录 {0} 不属于生产单 {1}").format(row.yarn_record, self.production_order))
					row.composition_summary = rec.get("composition_summary") or ""
					row.color_name = rec.get("color_name") or ""
					row.dye_lot = rec.get("dye_lot") or ""
					if not row.shelf_location:
						row.shelf_location = rec.get("shelf_location") or ""
					row.issued_bags = int(rec.get("issued_bags") or 0)
					row.issued_weight_kg = round(float(rec.get("issued_weight_kg") or 0.0), 2)

		if not self.return_status:
			self.return_status = RETURN_DRAFT


@frappe.whitelist()
def get_returnable_yarn_records(production_order: str) -> list[dict]:
	frappe.has_permission("Production Order", "read", production_order, throw=True)
	frappe.has_permission("Yarn Record", "read", throw=True)
	issued_filters = {"is_closed": 0, "issued_weight_kg": [">", 0]}
	fields = [
		"name",
		"composition_summary",
		"color_name",
		"dye_lot",
		"shelf_location",
		"issued_bags",
		"issued_weight_kg",
		"returned_bags",
		"returned_weight_kg",
	]
	own = frappe.get_all(
		"Yarn Record",
		filters={**issued_filters, "production_order": production_order},
		fields=fields,
		order_by="creation asc",
		limit_page_length=200,
	)
	return own + get_shared_yarn_records(production_order, issued_filters, fields)


@frappe.whitelist()
def submit_yarn_return(name: str, signature_url: str, returner_name: str = "") -> dict:
	doc = frappe.get_doc("Yarn Return", name)
	doc.check_permission("write")

	if not can_yarn_workshop(frappe.get_roles()):
		frappe.throw(_("仅车间/外机人员或纱线仓库主管可提交退纱单"), frappe.PermissionError)

	sig = (signature_url or "").strip()
	if not sig:
		frappe.throw(_("退纱人提交必须完成签名"))

	doc = frappe.get_doc("Yarn Return", name, for_update=True)
	if doc.return_status != RETURN_DRAFT:
		frappe.throw(_("当前状态为【{0}】，不可重复提交").format(doc.return_status))
	if not (doc.items or []):
		frappe.throw(_("请至少添加一项退仓纱线（无余纱可填 0）"))

	rec_names: list[str] = []
	seen_records: set[str] = set()
	for row in doc.items:
		if not row.yarn_record:
			frappe.throw(_("退纱明细中的纱线记录不能为空"))
		if row.yarn_record in seen_records:
			frappe.throw(_("退纱明细中存在重复的纱线记录: {0}").format(row.yarn_record))
		seen_records.add(row.yarn_record)
		rec_names.append(row.yarn_record)

	records_by_name = {
		rec_name: frappe.get_doc("Yarn Record", rec_name, for_update=True)
		for rec_name in sorted(rec_names)
	}

	for row in doc.items:
		rec = records_by_name[row.yarn_record]
		if int(rec.is_closed or 0):
			frappe.throw(_("{0}（{1}）已结案，不可重复退回").format(rec.composition_summary, rec.name))
		try:
			val = validate_yarn_return(
				row.return_weight_kg,
				rec.issued_weight_kg,
				rec.returned_weight_kg,
				row.return_bags,
				rec.issued_bags,
				rec.returned_bags,
			)
		except ValueError as exc:
			frappe.throw(f"{rec.composition_summary}（{rec.dye_lot}）：{exc}")
		row.return_weight_kg = val["return_weight_kg"]
		row.return_bags = val["return_bags"]
		row.issued_weight_kg = round(float(rec.issued_weight_kg or 0.0), 2)
		row.issued_bags = int(rec.issued_bags or 0)

	doc.returner_name = (returner_name or "").strip() or doc.returner_name or frappe.utils.get_fullname(frappe.session.user)
	doc.returner_signature = sig
	doc.returner_signed_by = frappe.session.user
	doc.returner_signed_on = frappe.utils.now_datetime()
	doc.return_status = RETURN_WAIT_SIGN
	doc.flags.allow_workflow_transition = True
	doc.flags.allow_return_transition = True
	doc.save()
	return doc.as_dict()


@frappe.whitelist()
def confirm_yarn_return(name: str, signature_url: str, signer_name: str = "") -> dict:
	doc = frappe.get_doc("Yarn Return", name)
	doc.check_permission("write")

	if not can_yarn_supervise(frappe.get_roles()):
		frappe.throw(_("仅纱线仓库主管可签收确认退纱"), frappe.PermissionError)

	sig = (signature_url or "").strip()
	if not sig:
		frappe.throw(_("仓库签收必须完成签名"))

	doc = frappe.get_doc("Yarn Return", name, for_update=True)
	if doc.return_status != RETURN_WAIT_SIGN:
		frappe.throw(_("仅【待仓库签收】状态的退纱单可执行签收"))
	if not (doc.items or []):
		frappe.throw(_("退纱明细不能为空"))

	rec_names: list[str] = []
	seen_records: set[str] = set()
	for row in doc.items:
		if not row.yarn_record:
			frappe.throw(_("退纱明细中的纱线记录不能为空"))
		if row.yarn_record in seen_records:
			frappe.throw(_("退纱明细中存在重复的纱线记录: {0}").format(row.yarn_record))
		seen_records.add(row.yarn_record)
		rec_names.append(row.yarn_record)

	records_by_name = {
		rec_name: frappe.get_doc("Yarn Record", rec_name, for_update=True)
		for rec_name in sorted(rec_names)
	}

	now_dt = frappe.utils.now_datetime()
	close_flag = 1 if int(doc.close_yarns or 0) else 0

	to_update: list[tuple[Document, dict, str]] = []
	for row in doc.items:
		rec = records_by_name[row.yarn_record]
		if int(rec.is_closed or 0):
			frappe.throw(_("{0}（{1}）已结案，不能重复签收退回").format(rec.composition_summary, rec.name))
		try:
			val = validate_yarn_return(
				row.return_weight_kg,
				rec.issued_weight_kg,
				rec.returned_weight_kg,
				row.return_bags,
				rec.issued_bags,
				rec.returned_bags,
			)
		except ValueError as exc:
			frappe.throw(f"{rec.composition_summary}（{rec.dye_lot}）：{exc}")
		loc = (row.shelf_location or "").strip()
		if val["return_weight_kg"] > 0 and loc:
			loc = _validate_shelf_location(loc)
		to_update.append((rec, val, loc))

	for rec, val, loc in to_update:
		rec.returned_weight_kg = round(float(rec.returned_weight_kg or 0.0) + val["return_weight_kg"], 2)
		rec.returned_bags = int(rec.returned_bags or 0) + val["return_bags"]
		if val["return_weight_kg"] > 0 and loc:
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
	doc.flags.allow_return_transition = True
	doc.save()
	return doc.as_dict()
