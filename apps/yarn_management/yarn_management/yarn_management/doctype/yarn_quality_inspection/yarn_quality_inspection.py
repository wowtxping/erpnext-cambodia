"""Controller and APIs for Yarn Quality Inspection (AQL 2.5 + Lab Tests + QC/QA signatures)."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document

from yarn_management.domain.aql import compute_yarn_aql_plan, evaluate_overall_yarn_verdict, tally_defect_rows
from yarn_management.domain.constants import (
	DEFECTIVE_YARN_LOCATION,
	QC_APPROVED_STATUSES,
	QC_CONCESSION,
	QC_DRAFT,
	QC_FAIL,
	QC_PASS,
	QC_PENDING,
	QC_WAIT_QA,
)
from yarn_management.domain.standards import (
	evaluate_gray_scale,
	evaluate_moisture,
	evaluate_shrinkage,
	evaluate_yarn_count,
)
from yarn_management.domain.workflow import can_yarn_qa, can_yarn_qc
from yarn_management.yarn_management.utils import compute_composition_standards_from_db


def _sync_record_qc(record_name: str, qc_status: str, inspection_name: str) -> None:
	if not record_name or not frappe.db.exists("Yarn Record", record_name):
		return
	rec = frappe.get_doc("Yarn Record", record_name)
	rec.qc_status = qc_status
	rec.latest_inspection = inspection_name
	if qc_status == QC_FAIL:
		if int(rec.is_closed or 0) or float(rec.issued_weight_kg or 0.0) > 0 or int(rec.issued_bags or 0) > 0:
			frappe.throw(_("该纱线已结案或已有出库记录，不能判不合格并移入隔离区"))
		rec.shelf_location = DEFECTIVE_YARN_LOCATION
		rec.is_stocked = 0
	elif rec.shelf_location == DEFECTIVE_YARN_LOCATION:
		rec.shelf_location = ""
	rec.flags.allow_system_sync = True
	rec.save(ignore_permissions=True)


class YarnQualityInspection(Document):
	def validate(self):
		prev = self.get_doc_before_save() if not self.is_new() else None
		allow_transition = self.flags.get("allow_qc_transition")
		if prev and prev.inspection_status == QC_WAIT_QA:
			if not allow_transition:
				frappe.throw(_("QC 已签名，待 QA 审核的质检单不能直接修改"), frappe.PermissionError)
			# Link validation runs before this hook and may refresh the fetched snapshot.
			for field in self.meta.get_fields_to_fetch("yarn_record"):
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
				self._validate_lab_completion()
			return

		if not allow_transition:
			previous_status = (prev.inspection_status or QC_DRAFT) if prev else QC_DRAFT
			if (self.inspection_status or QC_DRAFT) != previous_status:
				frappe.throw(_("请通过签名提交或 QA 审核变更检验状态"), frappe.PermissionError)
			if previous_status in (*QC_APPROVED_STATUSES, QC_FAIL) and "System Manager" not in set(frappe.get_roles()):
				frappe.throw(_("该质检单已由 QA 审核定案，不能直接修改"), frappe.PermissionError)

		if not self.yarn_record:
			frappe.throw(_("请选择关联纱线记录"))
		rec = frappe.db.get_value(
			"Yarn Record",
			self.yarn_record,
			[
				"production_order",
				"style_no",
				"customer",
				"composition_summary",
				"composition_json",
				"color_name",
				"dye_lot",
				"yarn_count",
				"received_bags",
				"received_weight_kg",
				"is_closed",
			],
			as_dict=True,
		)
		if not rec:
			frappe.throw(_("未找到纱线记录: {0}").format(self.yarn_record))
		if float(rec.get("received_weight_kg") or 0.0) <= 0:
			frappe.throw(_("该纱线实收重量为 0，尚未到货，无法创建质检"))
		if int(rec.get("is_closed") or 0):
			frappe.throw(_("该纱线记录已退回结案，不能质检"))

		self.production_order = rec.get("production_order") or ""
		self.style_no = rec.get("style_no") or ""
		self.customer = rec.get("customer") or ""
		self.composition_summary = rec.get("composition_summary") or ""
		self.composition_json = rec.get("composition_json") or ""
		self.color_name = rec.get("color_name") or ""
		self.dye_lot = rec.get("dye_lot") or ""
		self.yarn_count = rec.get("yarn_count") or ""

		if not int(self.lot_bags or 0):
			self.lot_bags = int(rec.get("received_bags") or 0)
		if not float(self.lot_weight_kg or 0.0):
			self.lot_weight_kg = round(float(rec.get("received_weight_kg") or 0.0), 2)

		# Always pull fresh blend standards from Yarn Fiber Standard
		try:
			std = compute_composition_standards_from_db(self.composition_json, self.composition_summary)
		except ValueError:
			std = {}
		if std:
			self.standard_regain_pct = std.get("standard_regain_pct") or 0.0
			self.standard_moisture_pct = std.get("standard_moisture_pct") or 0.0
			self.regain_tolerance_pct = 1.5 if std.get("regain_tolerance_pct") in (None, "") else std.get("regain_tolerance_pct")
			self.shrinkage_len_min = std.get("shrinkage_len_min") if std.get("shrinkage_len_min") not in (None, "") else -5.0
			self.shrinkage_len_max = std.get("shrinkage_len_max") if std.get("shrinkage_len_max") not in (None, "") else 3.0
			self.shrinkage_wid_min = std.get("shrinkage_wid_min") if std.get("shrinkage_wid_min") not in (None, "") else -5.0
			self.shrinkage_wid_max = std.get("shrinkage_wid_max") if std.get("shrinkage_wid_max") not in (None, "") else 3.0
			self.count_tolerance_pct = 3.5 if std.get("count_tolerance_pct") in (None, "") else std.get("count_tolerance_pct")

		sample_bags_arg = self.sample_bags
		sample_weight_arg = self.sample_weight_kg
		if prev and (
			int(prev.lot_bags or 0) != int(self.lot_bags or 0)
			or (prev.inspection_level or "II") != (self.inspection_level or "II")
			or abs(round(float(prev.lot_weight_kg or 0.0), 2) - round(float(self.lot_weight_kg or 0.0), 2)) > 1e-6
		):
			if int(self.sample_bags or 0) == int(prev.aql_sample_bags or 0):
				sample_bags_arg = None
			if abs(round(float(self.sample_weight_kg or 0.0), 2) - round(float(prev.aql_sample_weight_kg or 0.0), 2)) < 1e-6:
				sample_weight_arg = None

		try:
			plan = compute_yarn_aql_plan(
				self.lot_bags,
				self.lot_weight_kg,
				inspection_level=self.inspection_level or "II",
				sample_bags=sample_bags_arg,
				sample_weight_kg=sample_weight_arg,
				aql_major=2.5 if self.aql_major in (None, "") else self.aql_major,
				aql_minor=4.0 if self.aql_minor in (None, "") else self.aql_minor,
			)
		except ValueError as exc:
			frappe.throw(str(exc))
		for k, v in plan.items():
			self.set(k, v)

		# Evaluate 4 lab tests
		cnt_res = evaluate_yarn_count(
			self.nominal_count_nm,
			self.measured_count_nm,
			3.5 if self.count_tolerance_pct in (None, "") else self.count_tolerance_pct,
		)
		self.count_deviation_pct = cnt_res["deviation_pct"]
		self.count_result = cnt_res["result"]

		try:
			self.color_result = evaluate_gray_scale(self.color_gray_grade, self.color_min_grade or "4")
		except ValueError as exc:
			frappe.throw(str(exc))

		shr_res = evaluate_shrinkage(
			self.wash_before_len,
			self.wash_after_len,
			self.wash_before_wid,
			self.wash_after_wid,
			self.shrinkage_len_min if self.shrinkage_len_min is not None else -5.0,
			self.shrinkage_len_max if self.shrinkage_len_max is not None else 3.0,
			self.shrinkage_wid_min if self.shrinkage_wid_min is not None else -5.0,
			self.shrinkage_wid_max if self.shrinkage_wid_max is not None else 3.0,
		)
		self.length_shrinkage_pct = shr_res["length_shrinkage_pct"]
		self.width_shrinkage_pct = shr_res["width_shrinkage_pct"]
		self.shrinkage_result = shr_res["result"]

		measured_moisture = float(self.measured_moisture_pct or 0)
		if measured_moisture:
			self.zero_moisture_confirmed = 0
		moi_res = evaluate_moisture(
			measured_moisture if measured_moisture or self.zero_moisture_confirmed else None,
			self.standard_moisture_pct or 0.0,
			self.standard_regain_pct or 0.0,
			1.5 if self.regain_tolerance_pct in (None, "") else self.regain_tolerance_pct,
			mode=self.moisture_test_mode or "含水率 %",
		)
		self.moisture_diff_pct = moi_res["diff_pct"]
		self.moisture_result = moi_res["result"]

		# Tally defects
		rows_payload = []
		for row in self.defect_log or []:
			if row.defect:
				dinfo = frappe.db.get_value("Yarn Defect", row.defect, ["defect_name_zh", "category"], as_dict=True)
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
		self.qc_verdict = evaluate_overall_yarn_verdict(
			counts,
			self.ac_major,
			self.ac_minor,
			lab_results=self._lab_results(),
		)

		if self.inspection_status == QC_WAIT_QA:
			self._validate_lab_completion()
		if not self.inspection_status:
			self.inspection_status = QC_DRAFT

	def _lab_results(self) -> tuple[str, str, str, str]:
		return self.count_result, self.color_result, self.shrinkage_result, self.moisture_result

	def _validate_lab_completion(self) -> None:
		shrinkage_measured = all(float(value or 0) > 0 for value in (
			self.wash_before_len, self.wash_after_len, self.wash_before_wid, self.wash_after_wid,
		))
		moisture_measured = bool(float(self.measured_moisture_pct or 0) or self.zero_moisture_confirmed)
		if not shrinkage_measured or not moisture_measured or any(
			result not in ("PASS", "FAIL") for result in self._lab_results()
		):
			frappe.throw(_("请填写全部四项理化检验结果（如实测含水/回潮率为 0%，请勾选确认）"))


@frappe.whitelist()
def get_active_defects() -> list[dict]:
	return frappe.get_all(
		"Yarn Defect",
		filters={"is_active": 1},
		fields=["name", "defect_code", "defect_name_zh", "defect_name_en", "category"],
		order_by="sort_order asc, defect_code asc",
		limit_page_length=300,
	)


@frappe.whitelist()
def get_or_create_yarn_inspection(yarn_record: str) -> str:
	frappe.has_permission("Yarn Quality Inspection", "read", throw=True)
	frappe.has_permission("Yarn Record", "read", yarn_record, throw=True)
	existing = frappe.db.get_value(
		"Yarn Quality Inspection",
		{"yarn_record": yarn_record, "inspection_status": ["in", [QC_DRAFT, QC_WAIT_QA]]},
		"name",
	)
	if existing:
		return existing
	doc = frappe.get_doc(
		{
			"doctype": "Yarn Quality Inspection",
			"yarn_record": yarn_record,
			"inspection_date": frappe.utils.today(),
		}
	)
	doc.insert()
	_sync_record_qc(yarn_record, QC_DRAFT, doc.name)
	return doc.name


@frappe.whitelist()
def submit_yarn_qc_inspection(name: str, signature_url: str, signer_name: str = "") -> dict:
	doc = frappe.get_doc("Yarn Quality Inspection", name)
	doc.check_permission("write")

	if not can_yarn_qc(frappe.get_roles()):
		frappe.throw(_("仅纱线 QC 或仓库主管可提交质检结果"), frappe.PermissionError)
	if doc.inspection_status != QC_DRAFT:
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

	_sync_record_qc(doc.yarn_record, QC_WAIT_QA, doc.name)
	return doc.as_dict()


@frappe.whitelist()
def qa_review_yarn_inspection(
	name: str,
	decision: str,
	signature_url: str = "",
	qa_remarks: str = "",
	signer_name: str = "",
) -> dict:
	doc = frappe.get_doc("Yarn Quality Inspection", name)
	doc.check_permission("write")

	if not can_yarn_qa(frappe.get_roles()):
		frappe.throw(_("仅 QA 审核人员或主管可执行 QA 审核"), frappe.PermissionError)
	if doc.inspection_status != QC_WAIT_QA:
		frappe.throw(_("仅【待QA审核】状态的质检单可执行审核"))

	decision = (decision or "").strip()
	remarks = (qa_remarks or "").strip()
	rec_info = (
		frappe.db.get_value(
			"Yarn Record",
			doc.yarn_record,
			["is_closed", "issued_weight_kg", "issued_bags"],
			as_dict=True,
		)
		if doc.yarn_record
		else None
	)
	if rec_info and int(rec_info.get("is_closed") or 0):
		frappe.throw(_("该纱线记录已退回结案，不能执行 QA 审核"))
	if decision in ("不合格", "退回重检") and rec_info and (
		float(rec_info.get("issued_weight_kg") or 0.0) > 0 or int(rec_info.get("issued_bags") or 0) > 0
	):
		frappe.throw(_("该纱线已有出库记录，不能直接判不合格或退回重检"))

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
		_sync_record_qc(doc.yarn_record, QC_PENDING, doc.name)
		return doc.as_dict()

	if decision not in ("通过", "不合格", "特采放行"):
		frappe.throw(_("无效的 QA 审核结论: {0}").format(decision))

	sig = (signature_url or "").strip()
	if not sig:
		frappe.throw(_("QA 审核必须完成签名"))
	if decision == "特采放行" and not remarks:
		frappe.throw(_("特采放行必须填写原因/说明"))

	status_map = {"通过": QC_PASS, "不合格": QC_FAIL, "特采放行": QC_CONCESSION}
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

	_sync_record_qc(doc.yarn_record, target_status, doc.name)
	return doc.as_dict()
