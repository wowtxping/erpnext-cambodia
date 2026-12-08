"""Controller and APIs for Accessory Quality Inspection (AQL 2.5 + QC/QA dual signatures)."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document

from accessories_management.domain.aql import compute_aql_plan, evaluate_qc_verdict, tally_defect_rows
from accessories_management.domain.constants import (
	DEFECTIVE_CABINET_LOCATION,
	QC_APPROVED_STATUSES,
	QC_CONCESSION,
	QC_DRAFT,
	QC_FAIL,
	QC_PASS,
	QC_PENDING,
	QC_WAIT_QA,
)
from accessories_management.domain.workflow import can_qa, can_qc


def _sync_record_qc(record_name: str, qc_status: str, inspection_name: str) -> None:
	if not record_name or not frappe.db.exists("Accessory Record", record_name):
		return
	rec = frappe.get_doc("Accessory Record", record_name)
	rec.qc_status = qc_status
	rec.latest_inspection = inspection_name
	if qc_status == QC_FAIL:
		rec.shelf_location = DEFECTIVE_CABINET_LOCATION
		rec.is_stocked = 0
	elif qc_status in QC_APPROVED_STATUSES and rec.shelf_location == DEFECTIVE_CABINET_LOCATION:
		rec.shelf_location = ""
	rec.flags.allow_system_sync = True
	rec.save(ignore_permissions=True)

	if frappe.db.exists("DocType", "Accessory Trim Card Item"):
		trim_rows = frappe.get_all(
			"Accessory Trim Card Item",
			filters={"accessory_record": record_name},
			pluck="name",
			limit_page_length=50,
		)
		for row_name in trim_rows:
			frappe.db.set_value(
				"Accessory Trim Card Item",
				row_name,
				"qc_status",
				qc_status,
				update_modified=False,
			)


class AccessoryQualityInspection(Document):
	def validate(self):
		prev = self.get_doc_before_save() if not self.is_new() else None
		allow_transition = self.flags.get("allow_qc_transition")
		if prev and prev.inspection_status == QC_WAIT_QA:
			if not allow_transition:
				frappe.throw(_("QC 已签名，待 QA 审核的质检单不能直接修改"), frappe.PermissionError)
			# Link validation runs before this hook and may refresh the fetched snapshot.
			for field in self.meta.get_fields_to_fetch("accessory_record"):
				self.set(field.fieldname, prev.get(field.fieldname))
			for row, previous_row in zip(self.defect_log or [], prev.defect_log or [], strict=True):
				for field in row.meta.get_fields_to_fetch("defect"):
					row.set(field.fieldname, previous_row.get(field.fieldname))
			if self.inspection_status in QC_APPROVED_STATUSES:
				if self.inspection_status == QC_PASS and self.qc_verdict != "PASS":
					frappe.throw(_("系统判定未通过，请退回重检或选择特采放行并填写原因"))
				try:
					tally_defect_rows([row.as_dict() for row in self.defect_log or []])
				except ValueError as exc:
					frappe.throw(_("请退回重检并修正疵品明细：{0}").format(exc))
			return

		if not allow_transition:
			previous_status = (prev.inspection_status or QC_DRAFT) if prev else QC_DRAFT
			if (self.inspection_status or QC_DRAFT) != previous_status:
				frappe.throw(_("请通过签名提交或 QA 审核变更检验状态"), frappe.PermissionError)
			if previous_status in (*QC_APPROVED_STATUSES, QC_FAIL) and "System Manager" not in set(frappe.get_roles()):
				frappe.throw(_("该质检单已由 QA 审核定案，不能直接修改"), frappe.PermissionError)

		if not self.accessory_record:
			frappe.throw(_("请选择关联辅料记录"))
		rec = frappe.db.get_value(
			"Accessory Record",
			self.accessory_record,
			["production_order", "style_no", "customer", "accessory_type", "spec_note", "received_qty", "is_closed"],
			as_dict=True,
		)
		if not rec:
			frappe.throw(_("未找到辅料记录: {0}").format(self.accessory_record))
		if int(rec.get("received_qty") or 0) <= 0:
			frappe.throw(_("该辅料实收数量为 0，尚未到货，无法创建质检"))
		if int(rec.get("is_closed") or 0):
			frappe.throw(_("该辅料记录已退回结案，不能质检"))

		self.production_order = rec.get("production_order") or ""
		self.style_no = rec.get("style_no") or ""
		self.customer = rec.get("customer") or ""
		self.accessory_type = rec.get("accessory_type") or ""
		self.spec_note = rec.get("spec_note") or ""

		if not int(self.lot_qty or 0):
			self.lot_qty = int(rec.get("received_qty") or 0)

		plan = compute_aql_plan(
			self.lot_qty,
			inspection_level=self.inspection_level or "II",
			sample_size=self.sample_size,
			aql_major=self.aql_major or 2.5,
			aql_minor=self.aql_minor or 4.0,
		)
		for k, v in plan.items():
			self.set(k, v)

		rows_payload = []
		for row in self.defect_log or []:
			if row.defect:
				dinfo = frappe.db.get_value("Accessory Defect", row.defect, ["defect_name_zh", "category"], as_dict=True)
				if dinfo:
					if not row.defect_name:
						row.defect_name = dinfo.get("defect_name_zh") or ""
					if not row.category:
						row.category = dinfo.get("category") or "Major"
			rows_payload.append(
				{
					"item_no": row.item_no,
					"is_child": row.is_child,
					"category": row.category,
					"qty": row.qty,
					"defect_qty": row.defect_qty,
				}
			)

		try:
			counts = tally_defect_rows(rows_payload)
		except ValueError as exc:
			frappe.throw(str(exc))

		self.critical_count = counts["Critical"]
		self.major_count = counts["Major"]
		self.minor_count = counts["Minor"]
		self.total_defective_pcs = counts["total_defective_pcs"]
		self.total_defect_points = counts["total_defect_points"]
		self.qc_verdict = evaluate_qc_verdict(counts, self.ac_major, self.ac_minor)

		if not self.inspection_status:
			self.inspection_status = QC_DRAFT


@frappe.whitelist()
def get_active_defects() -> list[dict]:
	frappe.has_permission("Accessory Quality Inspection", "read", throw=True)
	return frappe.get_all(
		"Accessory Defect",
		filters={"is_active": 1},
		fields=[
			"name",
			"defect_code",
			"defect_name_zh",
			"defect_name_en",
			"defect_name_km",
			"category",
			"applicable_category",
		],
		order_by="sort_order asc, defect_code asc",
		limit_page_length=300,
	)


@frappe.whitelist()
def get_or_create_inspection(accessory_record: str) -> str:
	frappe.has_permission("Accessory Quality Inspection", "read", throw=True)
	frappe.has_permission("Accessory Record", "read", accessory_record, throw=True)
	existing = frappe.db.get_value(
		"Accessory Quality Inspection",
		{"accessory_record": accessory_record, "inspection_status": ["in", [QC_DRAFT, QC_WAIT_QA]]},
		"name",
	)
	if existing:
		return existing

	rec = frappe.db.get_value(
		"Accessory Record",
		accessory_record,
		["name", "qc_status", "is_closed", "is_stocked", "issued_qty", "latest_inspection"],
		as_dict=True,
	)
	if not rec:
		frappe.throw(_("未找到辅料记录: {0}").format(accessory_record))
	if (
		rec.get("qc_status") in QC_APPROVED_STATUSES
		or int(rec.get("is_closed") or 0)
		or int(rec.get("is_stocked") or 0)
		or int(rec.get("issued_qty") or 0) > 0
	):
		if rec.get("latest_inspection"):
			return rec["latest_inspection"]
		frappe.throw(_("当前辅料记录状态不允许新建质检单"))

	doc = frappe.get_doc(
		{
			"doctype": "Accessory Quality Inspection",
			"accessory_record": accessory_record,
			"inspection_date": frappe.utils.today(),
		}
	)
	doc.insert()
	_sync_record_qc(accessory_record, QC_DRAFT, doc.name)
	return doc.name


@frappe.whitelist()
def submit_qc_inspection(name: str, signature_url: str, signer_name: str = "") -> dict:
	doc = frappe.get_doc("Accessory Quality Inspection", name)
	doc.check_permission("write")

	if not can_qc(frappe.get_roles()):
		frappe.throw(_("仅辅料 QC 或仓库主管可提交质检结果"), frappe.PermissionError)

	if doc.inspection_status not in (QC_DRAFT,):
		frappe.throw(_("当前状态为【{0}】，不可重复提交").format(doc.inspection_status))

	sig = (signature_url or "").strip()
	if not sig:
		frappe.throw(_("QC 提交必须完成签名"))

	doc.qc_signature = sig
	doc.qc_signed_by = frappe.session.user
	doc.qc_signed_by_name = (signer_name or "").strip() or frappe.utils.get_fullname(frappe.session.user)
	doc.qc_signed_on = frappe.utils.now_datetime()
	doc.inspection_status = QC_WAIT_QA
	doc.flags.allow_qc_transition = True
	doc.save()

	_sync_record_qc(doc.accessory_record, QC_WAIT_QA, doc.name)
	return doc.as_dict()


@frappe.whitelist()
def qa_review_inspection(
	name: str,
	decision: str,
	signature_url: str = "",
	qa_remarks: str = "",
	signer_name: str = "",
) -> dict:
	doc = frappe.get_doc("Accessory Quality Inspection", name)
	doc.check_permission("write")

	if not can_qa(frappe.get_roles()):
		frappe.throw(_("仅 QA 审核人员或主管可执行 QA 审核"), frappe.PermissionError)

	if doc.inspection_status != QC_WAIT_QA:
		frappe.throw(_("仅【待QA审核】状态的质检单可执行审核"))

	decision = (decision or "").strip()
	remarks = (qa_remarks or "").strip()

	if decision == "退回重检":
		if not remarks:
			frappe.throw(_("退回重检必须填写审核说明"))
		doc.inspection_status = QC_DRAFT
		doc.qc_verdict = ""
		doc.qa_decision = ""
		doc.qa_remarks = remarks
		doc.qc_signature = ""
		doc.qc_signed_by = ""
		doc.qc_signed_by_name = ""
		doc.qc_signed_on = None
		doc.qa_signature = ""
		doc.qa_signed_by = ""
		doc.qa_signed_by_name = ""
		doc.qa_signed_on = None
		doc.flags.allow_qc_transition = True
		doc.save()
		_sync_record_qc(doc.accessory_record, QC_PENDING, doc.name)
		return doc.as_dict()

	if decision not in ("通过", "不合格", "特采放行"):
		frappe.throw(_("无效的 QA 审核结论: {0}").format(decision))

	sig = (signature_url or "").strip()
	if not sig:
		frappe.throw(_("QA 审核必须完成签名"))
	if decision == "特采放行" and not remarks:
		frappe.throw(_("特采放行必须填写原因/说明"))

	status_map = {
		"通过": QC_PASS,
		"不合格": QC_FAIL,
		"特采放行": QC_CONCESSION,
	}
	target_status = status_map[decision]

	doc.qa_decision = decision
	doc.qa_remarks = remarks
	doc.qa_signature = sig
	doc.qa_signed_by = frappe.session.user
	doc.qa_signed_by_name = (signer_name or "").strip() or frappe.utils.get_fullname(frappe.session.user)
	doc.qa_signed_on = frappe.utils.now_datetime()
	doc.inspection_status = target_status
	doc.flags.allow_qc_transition = True
	doc.save()

	_sync_record_qc(doc.accessory_record, target_status, doc.name)
	return doc.as_dict()


@frappe.whitelist()
def preview_inspection_plan(
	accessory_record: str,
	inspection_level: str = "II",
	lot_qty: int | float | None = None,
	sample_size: int | float | None = 0,
	aql_major: float = 2.5,
	aql_minor: float = 4.0,
) -> dict:
	"""Return the auto-filled lot size and AQL sample/Ac/Re numbers for the form."""
	frappe.has_permission("Accessory Record", "read", accessory_record, throw=True)
	rec = frappe.db.get_value(
		"Accessory Record",
		accessory_record,
		["received_qty"],
		as_dict=True,
	)
	if not rec:
		frappe.throw(_("未找到辅料记录: {0}").format(accessory_record))
	lot = frappe.utils.cint(lot_qty)
	if lot <= 0:
		lot = frappe.utils.cint(rec.get("received_qty"))
	sample = frappe.utils.cint(sample_size)
	aql_maj = frappe.utils.flt(aql_major) or 2.5
	aql_min = frappe.utils.flt(aql_minor) or 4.0
	plan = compute_aql_plan(
		lot,
		inspection_level=inspection_level or "II",
		sample_size=sample,
		aql_major=aql_maj,
		aql_minor=aql_min,
	)
	return {"lot_qty": lot, **plan}
