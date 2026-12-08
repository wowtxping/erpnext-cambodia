"""Controller and API endpoints for 8-department Completion Orders."""

from __future__ import annotations

import base64
import datetime
import mimetypes
import os
import re

import frappe
from frappe import _
from frappe.model.document import Document

from completion.domain.workflow import (
	ACTIVE_EDITABLE_STAGE_STATUSES,
	DEFAULT_WORK_GROUP,
	DEPARTMENTS,
	DEPT_SUPERVISOR_ROLES,
	ISSUED_QTY_LABELS,
	PACKING_DEPARTMENT,
	STAGE_DONE,
	STAGE_DRAFT,
	STAGE_MULTI,
	STAGE_NA,
	STAGE_PENDING,
	STAGE_RETURNED,
	STAGE_WAITING,
	STATUS_COMPLETED,
	STATUS_PENDING_APPROVAL,
	VALID_WORK_GROUPS,
	_parse_non_negative_int,
	apply_manager_return,
	build_initial_stages,
	can_approve_or_return,
	can_create_for_department,
	can_edit_department,
	compute_order_summary,
	compute_stage_variances,
	department_total,
	find_previous_completed_stage,
	get_user_departments,
	normalize_issued_qty,
	normalize_packing_quantities,
	resolve_start_department,
	validate_department_finish,
	validate_extra_entry,
	validate_stage_submission,
)

_LOCKED_STAGE_FIELDS = (
	"department",
	"department_order",
	"stage_status",
	"multi_row",
	"supervisor_signature",
	"signed_by",
	"signed_by_name",
	"signed_on",
	"order_variance",
	"variance_status",
	"prev_department",
	"prev_completed_qty",
	"has_prev_dept",
	"prev_variance",
	"total_completed_qty",
	"total_issued_qty",
	"entry_count",
)
_USER_STAGE_FIELDS = (
	"is_skipped",
	"skip_reason",
	"work_group",
	"completion_date",
	"completed_qty",
	"shipped_qty",
	"stock_qty",
	"issued_qty",
	"variance_reason",
)
_ENTRY_FIELDS = (
	"department",
	"entry_no",
	"work_group",
	"completion_date",
	"completed_qty",
	"issued_qty",
	"variance_reason",
	"order_variance",
	"variance_status",
	"prev_department",
	"prev_completed_qty",
	"has_prev_dept",
	"prev_variance",
	"supervisor_signature",
	"signed_by",
	"signed_by_name",
	"signed_on",
)
_VARIANCE_FIELDS = (
	"order_variance",
	"variance_status",
	"has_prev_dept",
	"prev_department",
	"prev_completed_qty",
	"prev_variance",
)


def _entries_by_department(doc) -> dict:
	"""Extra signed rows per department, ordered by entry_no (row 1 lives in ``stages``)."""
	grouped: dict = {}
	for entry in getattr(doc, "extra_entries", None) or []:
		grouped.setdefault(entry.department, []).append(entry)
	for rows in grouped.values():
		rows.sort(key=lambda e: int(e.entry_no or 0))
	return grouped


def _normalize_guard_value(val):
	if val is None or val == "":
		return ""
	if isinstance(val, (datetime.date, datetime.datetime)):
		return str(val)
	return val


def _fetch_po_snapshot(production_order: str) -> dict:
	if not production_order:
		frappe.throw(_("请选择生产单"))
	po = frappe.db.get_value(
		"Production Order",
		production_order,
		["name", "factory", "customer", "style_no", "styling", "gauge", "process", "qty", "delivery_date"],
		as_dict=True,
	)
	if not po:
		frappe.throw(_("未找到生产单: {0}").format(production_order))
	start_dept = resolve_start_department(po.get("process"))
	return {
		"production_order": po["name"],
		"factory": po.get("factory") or "",
		"customer": po.get("customer") or "",
		"style_no": po.get("style_no") or "",
		"styling": po.get("styling") or "",
		"gauge": po.get("gauge") or "",
		"route_process": po.get("process") or "",
		"order_qty": int(po.get("qty") or 0),
		"delivery_date": str(po["delivery_date"]) if po.get("delivery_date") else None,
		"start_department": start_dept,
	}


class CompletionOrder(Document):
	def before_validate(self):
		if self.is_new() and self.production_order:
			has_valid_stages = len(self.stages or []) == len(DEPARTMENTS) and all(
				getattr(row, "department", None) for row in (self.stages or [])
			)
			if not has_valid_stages:
				snap = _fetch_po_snapshot(self.production_order)
				for key, val in snap.items():
					if key != "production_order":
						self.set(key, val)
				self._normalize_initial_stages(snap["start_department"])

	def before_insert(self):
		snap = _fetch_po_snapshot(self.production_order)
		existing = frappe.db.get_value(
			"Completion Order",
			{"production_order": self.production_order},
			"name",
		)
		if existing:
			frappe.throw(_("生产单 {0} 已存在完工单：{1}").format(self.production_order, existing))

		for key, val in snap.items():
			if key != "production_order":
				self.set(key, val)

		start_dept = snap["start_department"]
		roles = frappe.get_roles()
		if not can_create_for_department(roles, start_dept):
			req_role = DEPT_SUPERVISOR_ROLES.get(start_dept, start_dept)
			frappe.throw(
				_("本生产单起始部门为【{0}】，仅{0}主管角色（{1}）可创建完工单").format(
					start_dept, req_role
				),
				frappe.PermissionError,
			)

		if not self.stages:
			self._init_stages(start_dept)
		else:
			self._normalize_initial_stages(start_dept)

	def validate(self):
		snap = _fetch_po_snapshot(self.production_order)
		for key, val in snap.items():
			if key != "production_order":
				self.set(key, val)

		if not self.stages:
			self._init_stages(snap["start_department"])

		prev_doc = self.get_doc_before_save() if not self.is_new() else None
		roles = frappe.get_roles()
		is_admin = "System Manager" in set(roles)

		if prev_doc and prev_doc.production_order and prev_doc.production_order != self.production_order:
			frappe.throw(_("生产单不可修改，请新建完工单"))

		if prev_doc and not self.flags.get("allow_stage_transition"):
			if prev_doc.overall_status == STATUS_COMPLETED and not is_admin:
				frappe.throw(_("完工单已审批完成，不能直接修改"), frappe.PermissionError)
			self._guard_direct_save(prev_doc, roles, is_admin)

		self._recalculate_rows_and_summary()

	def _init_stages(self, start_dept: str) -> None:
		today_str = frappe.utils.today()
		self.set("stages", [])
		for row in build_initial_stages(start_dept):
			if row["department"] == start_dept:
				row["completion_date"] = today_str
			self.append("stages", row)

	def _normalize_initial_stages(self, start_dept: str) -> None:
		by_dept = {row.department: row for row in self.stages if row.department}
		today_str = frappe.utils.today()
		defaults = build_initial_stages(start_dept)
		self.set("stages", [])
		for base in defaults:
			dept = base["department"]
			existing = by_dept.get(dept)
			if existing and base["stage_status"] != STAGE_NA:
				row_data = {**base}
				if dept == start_dept:
					row_data["work_group"] = (existing.work_group or "").strip() or DEFAULT_WORK_GROUP
					if row_data["work_group"] not in VALID_WORK_GROUPS:
						row_data["work_group"] = DEFAULT_WORK_GROUP
					row_data["completion_date"] = existing.completion_date or today_str
					row_data["completed_qty"] = existing.completed_qty
					row_data["shipped_qty"] = existing.shipped_qty
					row_data["stock_qty"] = existing.stock_qty
					row_data["issued_qty"] = existing.issued_qty
					row_data["variance_reason"] = existing.variance_reason or ""
					row_data["is_skipped"] = 1 if existing.is_skipped else 0
					row_data["skip_reason"] = existing.skip_reason or ""
				self.append("stages", row_data)
			else:
				if dept == start_dept:
					base["completion_date"] = today_str
				self.append("stages", base)

	def _guard_direct_save(self, prev_doc, roles, is_admin: bool) -> None:
		if len(self.stages) != len(DEPARTMENTS):
			frappe.throw(_("各部门明细固定为 8 个部门，不允许增删行"))

		prev_rows = sorted(prev_doc.stages, key=lambda row: int(row.department_order or 0))
		rows = sorted(self.stages, key=lambda row: int(row.department_order or 0))
		identity = lambda row: (row.name, row.department, int(row.department_order or 0))
		if [identity(row) for row in rows] != [identity(row) for row in prev_rows]:
			frappe.throw(_("不允许修改部门名称、顺序或替换明细行"))
		if {row.department for row in rows} != set(DEPARTMENTS):
			frappe.throw(_("各部门明细必须完整且不可重复"))

		prev_by_dept = {row.department: row for row in prev_doc.stages}
		active_dept = prev_doc.current_department

		for row in self.stages:
			prev_row = prev_by_dept.get(row.department)
			if not prev_row:
				frappe.throw(_("不允许修改部门名称或顺序"))
			assert prev_row is not None

			for fieldname in _LOCKED_STAGE_FIELDS:
				if _normalize_guard_value(row.get(fieldname)) != _normalize_guard_value(prev_row.get(fieldname)):
					if not is_admin:
						frappe.throw(_("请使用【保存草稿】或【主管签名并完工提交】操作部门进度"))

			if row.department != active_dept:
				for editable in _USER_STAGE_FIELDS:
					if _normalize_guard_value(row.get(editable)) != _normalize_guard_value(prev_row.get(editable)) and not is_admin:
						frappe.throw(_("非当前待办部门【{0}】不可修改").format(row.department), frappe.PermissionError)
			else:
				changed_active = any(
					_normalize_guard_value(row.get(f)) != _normalize_guard_value(prev_row.get(f))
					for f in _USER_STAGE_FIELDS
				)
				if changed_active and not can_edit_department(roles, active_dept):
					frappe.throw(_("仅【{0}】主管可填写本部门完工数据").format(active_dept), frappe.PermissionError)

		prev_entries = [
			tuple(_normalize_guard_value(e.get(f)) for f in ("name", *_ENTRY_FIELDS))
			for e in (prev_doc.get("extra_entries") or [])
		]
		curr_entries = [
			tuple(_normalize_guard_value(e.get(f)) for f in ("name", *_ENTRY_FIELDS))
			for e in (self.get("extra_entries") or [])
		]
		if prev_entries != curr_entries and not is_admin:
			frappe.throw(_("同部门追加行只能通过【添加一行并签名提交】操作"), frappe.PermissionError)

		for mfield in ("manager_signature", "approved_by", "approved_by_name", "approved_on", "return_reason", "returned_department", "returned_by", "returned_on"):
			if _normalize_guard_value(self.get(mfield)) != _normalize_guard_value(prev_doc.get(mfield)) and not is_admin:
				frappe.throw(_("经理审批或退回请使用专用审批操作"))

	def _recalculate_rows_and_summary(self) -> None:
		order_qty = int(self.order_qty or 0)
		ordered_rows = sorted(self.stages, key=lambda r: int(r.department_order or 0))
		entries_by_dept = _entries_by_department(self)
		stage_dicts: list[dict] = []
		waiting_for_correction = False

		for idx, row in enumerate(ordered_rows):
			extras = entries_by_dept.get(row.department, [])
			counts_qty = row.stage_status in (STAGE_DRAFT, STAGE_RETURNED, STAGE_DONE, STAGE_MULTI) and not row.is_skipped
			own_qty = row.completed_qty if counts_qty else None
			dept_total = department_total(own_qty, [e.completed_qty for e in extras]) if counts_qty or extras else None
			issued_values = [v for v in [row.issued_qty if counts_qty else None, *(e.issued_qty for e in extras)] if v not in (None, "")]
			if row.department not in ISSUED_QTY_LABELS:
				row.issued_qty = None
				issued_values = []
			row.total_completed_qty = dept_total
			row.total_issued_qty = sum(int(v) for v in issued_values) if issued_values else None
			row.entry_count = 1 + len(extras)
			# Keep later submitted comparisons on the last submitted quantities until the correction is signed,
			# but still clear unstarted or empty-draft rows so Int DEFAULT 0 never persists bogus variances.
			if waiting_for_correction:
				if row.stage_status in (STAGE_NA, STAGE_WAITING, STAGE_PENDING) or (
					row.stage_status == STAGE_DRAFT
					and not (
						row.completed_qty is not None
						and row.completed_qty != ""
						and (
							int(row.completed_qty or 0) > 0
							or bool((row.variance_reason or "").strip())
							or bool(getattr(getattr(row, "flags", None), "completed_qty_entered", False))
						)
					)
				):
					row.shipped_qty = None
					row.stock_qty = None
					row.order_variance = None
					row.variance_status = ""
					row.has_prev_dept = 0
					row.prev_department = ""
					row.prev_completed_qty = None
					row.prev_variance = None
					if row.stage_status == STAGE_NA:
						row.work_group = ""
			else:
				if (
					row.department != PACKING_DEPARTMENT
					or row.stage_status in (STAGE_NA, STAGE_WAITING, STAGE_PENDING)
					or row.is_skipped
					or row.completed_qty in (None, "")
				):
					row.shipped_qty = None
					row.stock_qty = None
				else:
					packing = {"shipped_qty": None, "stock_qty": None}
					try:
						packing = normalize_packing_quantities(row.completed_qty, row.shipped_qty, row.stock_qty)
					except ValueError as exc:
						frappe.throw(str(exc))
					row.shipped_qty = packing["shipped_qty"]
					row.stock_qty = packing["stock_qty"]

				if row.stage_status in (STAGE_NA, STAGE_WAITING, STAGE_PENDING) or row.is_skipped:
					row.order_variance = None
					row.variance_status = ""
					row.has_prev_dept = 0
					row.prev_department = ""
					row.prev_completed_qty = None
					row.prev_variance = None
					if row.stage_status == STAGE_NA:
						row.work_group = ""
				elif row.stage_status == STAGE_DRAFT:
					has_draft_qty = row.completed_qty is not None and row.completed_qty != "" and (
						int(row.completed_qty or 0) > 0
						or bool((row.variance_reason or "").strip())
						or bool(getattr(getattr(row, "flags", None), "completed_qty_entered", False))
					)
					if has_draft_qty:
						prev_stage = find_previous_completed_stage(stage_dicts, idx)
						var = compute_stage_variances(int(dept_total or 0), order_qty, prev_stage)
						row.order_variance = var["order_variance"]
						row.variance_status = var["variance_status"]
						row.has_prev_dept = var["has_prev_dept"]
						row.prev_department = var["prev_department"]
						row.prev_completed_qty = var["prev_completed_qty"]
						row.prev_variance = var["prev_variance"]
					else:
						row.order_variance = None
						row.variance_status = ""
						row.has_prev_dept = 0
						row.prev_department = ""
						row.prev_completed_qty = None
						row.prev_variance = None
				elif dept_total is not None:
					prev_stage = find_previous_completed_stage(stage_dicts, idx)
					var = compute_stage_variances(int(dept_total), order_qty, prev_stage)
					row.order_variance = var["order_variance"]
					row.variance_status = var["variance_status"]
					row.has_prev_dept = var["has_prev_dept"]
					row.prev_department = var["prev_department"]
					row.prev_completed_qty = var["prev_completed_qty"]
					row.prev_variance = var["prev_variance"]
				else:
					row.order_variance = None
					row.variance_status = ""
					row.has_prev_dept = 0
					row.prev_department = ""
					row.prev_completed_qty = None
					row.prev_variance = None

			stage_dicts.append(
				{
					"department": row.department,
					"department_order": row.department_order,
					"stage_status": row.stage_status,
					"is_skipped": row.is_skipped,
					"work_group": row.work_group,
					"completion_date": row.completion_date,
					"completed_qty": dept_total if dept_total is not None else row.completed_qty,
					"order_variance": row.order_variance,
					"prev_variance": row.prev_variance,
				}
			)

			# Only the last row of a department shows 对比款号 / 对比上部门 (on the department total).
			for pos, entry in enumerate(extras):
				is_last = pos == len(extras) - 1
				for fieldname in _VARIANCE_FIELDS:
					if is_last:
						entry.set(fieldname, row.get(fieldname))
					else:
						entry.set(fieldname, 0 if fieldname == "has_prev_dept" else ("" if fieldname in ("variance_status", "prev_department") else None))

			if row.stage_status in (STAGE_RETURNED, STAGE_MULTI):
				# Later departments keep their last comparisons until this department is finished.
				waiting_for_correction = True

		summary = compute_order_summary(stage_dicts, approved=bool(self.approved_on and self.manager_signature))
		for key, val in summary.items():
			self.set(key, val)


def _find_stage_index(doc: CompletionOrder, department: str) -> int:
	for idx, row in enumerate(doc.stages):
		if row.department == department:
			return idx
	frappe.throw(_("未找到部门: {0}").format(department))
	return -1


@frappe.whitelist()
def get_production_order_defaults(production_order: str) -> dict:
	frappe.has_permission("Production Order", "read", production_order, throw=True)
	snap = _fetch_po_snapshot(production_order)
	existing = frappe.db.get_value(
		"Completion Order",
		{"production_order": production_order},
		"name",
	)
	roles = frappe.get_roles()
	start_dept = snap["start_department"]
	return {
		**snap,
		"existing_completion_order": existing or "",
		"can_create": can_create_for_department(roles, start_dept),
		"can_open_completion": bool(frappe.has_permission("Completion Order", "read")),
		"required_role": DEPT_SUPERVISOR_ROLES.get(start_dept, ""),
	}


@frappe.whitelist()
def get_user_completion_context() -> dict:
	roles = frappe.get_roles()
	return {
		"user": frappe.session.user,
		"roles": roles,
		"departments": get_user_departments(roles),
		"can_manage": can_approve_or_return(roles),
	}


@frappe.whitelist()
def save_stage_draft(
	name: str,
	department: str,
	work_group: str | None = None,
	completion_date: str | None = None,
	completed_qty=None,
	shipped_qty=None,
	stock_qty=None,
	variance_reason: str = "",
	is_skipped: int | str = 0,
	skip_reason: str = "",
	issued_qty=None,
) -> dict:
	doc = frappe.get_doc("Completion Order", name, for_update=True)
	doc.check_permission("write")

	if doc.overall_status == STATUS_COMPLETED:
		frappe.throw(_("完工单已审批完成，不能再修改"))

	if not can_edit_department(frappe.get_roles(), department):
		frappe.throw(_("仅【{0}】主管角色可保存本部门草稿").format(department), frappe.PermissionError)

	idx = _find_stage_index(doc, department)
	row = doc.stages[idx]
	if department != doc.current_department or row.stage_status not in ACTIVE_EDITABLE_STAGE_STATUSES:
		frappe.throw(_("部门【{0}】当前状态为 {1}，或并非当前待办部门，不可编辑").format(department, row.stage_status))

	skipped_flag = 1 if int(is_skipped or 0) else 0
	row.is_skipped = skipped_flag
	if skipped_flag:
		row.skip_reason = (skip_reason or "").strip()
		row.work_group = ""
		row.completion_date = None
		row.completed_qty = None
		row.shipped_qty = None
		row.stock_qty = None
		row.issued_qty = None
		row.variance_reason = ""
	else:
		row.skip_reason = ""
		group_val = (work_group or "").strip() or row.work_group or DEFAULT_WORK_GROUP
		if group_val not in VALID_WORK_GROUPS:
			frappe.throw(_("无效的组别: {0}").format(group_val))
		row.work_group = group_val
		row.completion_date = completion_date or row.completion_date or frappe.utils.today()
		if completed_qty in (None, ""):
			row.completed_qty = None
		else:
			try:
				row.completed_qty = _parse_non_negative_int(completed_qty)
			except ValueError as exc:
				raise frappe.ValidationError(str(exc)) from exc
			if not hasattr(row, "flags") or row.flags is None:
				row.flags = frappe._dict()
			row.flags.completed_qty_entered = True
		if department == PACKING_DEPARTMENT:
			try:
				packing = normalize_packing_quantities(row.completed_qty, shipped_qty, stock_qty)
			except ValueError as exc:
				raise frappe.ValidationError(str(exc)) from exc
		else:
			packing = {"shipped_qty": None, "stock_qty": None}
		row.shipped_qty = packing["shipped_qty"]
		row.stock_qty = packing["stock_qty"]
		try:
			row.issued_qty = normalize_issued_qty(department, issued_qty)
		except ValueError as exc:
			raise frappe.ValidationError(str(exc)) from exc
		row.variance_reason = (variance_reason or "").strip()

	if row.stage_status == STAGE_PENDING:
		row.stage_status = STAGE_DRAFT

	doc.flags.allow_stage_transition = True
	doc.save()
	return doc.as_dict()


@frappe.whitelist()
def complete_stage(
	name: str,
	department: str,
	signature_url: str,
	work_group: str | None = None,
	completion_date: str | None = None,
	completed_qty=None,
	shipped_qty=None,
	stock_qty=None,
	variance_reason: str = "",
	is_skipped: int | str = 0,
	skip_reason: str = "",
	issued_qty=None,
	multi_row: int | str = 0,
) -> dict:
	doc = frappe.get_doc("Completion Order", name, for_update=True)
	doc.check_permission("write")

	if doc.overall_status == STATUS_COMPLETED:
		frappe.throw(_("完工单已审批完成，不能再修改"))

	if not can_edit_department(frappe.get_roles(), department):
		frappe.throw(_("仅【{0}】主管角色可提交本部门完工").format(department), frappe.PermissionError)

	ordered_rows = sorted(doc.stages, key=lambda r: int(r.department_order or 0))
	idx = next(
		(pos for pos, stage in enumerate(ordered_rows) if stage.department == department),
		None,
	)
	if idx is None:
		frappe.throw(_("未找到部门: {0}").format(department))
		raise RuntimeError("unreachable")
	assert idx is not None
	row = ordered_rows[idx]
	if department != doc.current_department or row.stage_status not in ACTIVE_EDITABLE_STAGE_STATUSES:
		frappe.throw(_("部门【{0}】当前状态为 {1}，或并非当前待办部门，不可提交").format(department, row.stage_status))

	stage_dicts = _stage_dicts_with_totals(doc, ordered_rows)
	prev_stage = find_previous_completed_stage(stage_dicts, idx)
	extra_total = sum(int(e.completed_qty or 0) for e in _entries_by_department(doc).get(department, []))

	try:
		normalized = validate_stage_submission(
			{
				"signature_url": signature_url,
				"is_skipped": is_skipped,
				"skip_reason": skip_reason,
				"work_group": work_group if work_group is not None else (row.work_group or DEFAULT_WORK_GROUP),
				"completion_date": completion_date or row.completion_date or frappe.utils.today(),
				"completed_qty": completed_qty,
				"shipped_qty": shipped_qty,
				"stock_qty": stock_qty,
				"issued_qty": issued_qty,
				"extra_total": extra_total,
				"multi_row": 0 if int(is_skipped or 0) else multi_row,
				"variance_reason": variance_reason,
			},
			int(doc.order_qty or 0),
			prev_stage,
			department,
		)
	except ValueError as exc:
		frappe.throw(str(exc))

	for key, val in normalized.items():
		row.set(key, val)
	row.signed_by = frappe.session.user
	row.signed_by_name = frappe.utils.get_fullname(frappe.session.user)
	row.signed_on = frappe.utils.now_datetime()

	if row.stage_status != STAGE_MULTI:
		_promote_next(ordered_rows, idx)

	doc.flags.allow_stage_transition = True
	doc.save()
	return doc.as_dict()


def _promote_next(ordered_rows, idx: int) -> None:
	next_idx = idx + 1
	if next_idx < len(ordered_rows):
		next_row = ordered_rows[next_idx]
		if next_row.stage_status in (STAGE_WAITING, "", None):
			next_row.stage_status = STAGE_PENDING
			if not next_row.work_group:
				next_row.work_group = DEFAULT_WORK_GROUP
			if not next_row.completion_date:
				next_row.completion_date = frappe.utils.today()


def _load_multi_department(name: str, department: str, action: str):
	"""Shared guards for adding a row to / finishing a 多行中 department."""
	doc = frappe.get_doc("Completion Order", name, for_update=True)
	doc.check_permission("write")

	if doc.overall_status == STATUS_COMPLETED:
		frappe.throw(_("完工单已审批完成，不能再{0}").format(action))

	if not can_edit_department(frappe.get_roles(), department):
		frappe.throw(_("仅【{0}】主管角色可{1}").format(department, action), frappe.PermissionError)

	ordered_rows = sorted(doc.stages, key=lambda r: int(r.department_order or 0))
	idx = next((pos for pos, stage in enumerate(ordered_rows) if stage.department == department), None)
	if idx is None:
		frappe.throw(_("未找到部门: {0}").format(department))
		raise RuntimeError("unreachable")
	row = ordered_rows[idx]
	if row.stage_status != STAGE_MULTI:
		frappe.throw(_("部门【{0}】未勾选「分多行提交」或已完成，不能{1}").format(department, action))
	return doc, ordered_rows, idx, row


def _stage_dicts_with_totals(doc, ordered_rows) -> list[dict]:
	"""Stage dicts whose completed_qty is the department total (row 1 + extra signed rows)."""
	entries_by_dept = _entries_by_department(doc)
	out = []
	for r in ordered_rows:
		extras = entries_by_dept.get(r.department, [])
		total = department_total(r.completed_qty, [e.completed_qty for e in extras])
		out.append(
			{
				"department": r.department,
				"department_order": r.department_order,
				"stage_status": r.stage_status,
				"completed_qty": total,
			}
		)
	return out


@frappe.whitelist()
def add_department_entry(
	name: str,
	department: str,
	signature_url: str,
	work_group: str | None = None,
	completion_date: str | None = None,
	completed_qty=None,
	issued_qty=None,
	variance_reason: str = "",
	is_last: int | str = 0,
) -> dict:
	"""A supervisor of a 多行中 department adds one more signed row.

	The department total is the sum of its rows. ``is_last`` finishes the department: only then
	are 对比款号 / 对比上部门 checked (on the total) and the next department started.
	"""
	doc, ordered_rows, idx, row = _load_multi_department(name, department, "添加新行")
	last = bool(int(is_last or 0))

	stage_dicts = _stage_dicts_with_totals(doc, ordered_rows)
	prev_stage = find_previous_completed_stage(stage_dicts, idx)
	extras = _entries_by_department(doc).get(department, [])
	try:
		normalized = validate_extra_entry(
			{
				"signature_url": signature_url,
				"work_group": work_group,
				"completion_date": completion_date or frappe.utils.today(),
				"completed_qty": completed_qty,
				"issued_qty": issued_qty,
				"variance_reason": variance_reason,
			},
			department,
			int(doc.order_qty or 0),
			stage_dicts[idx]["completed_qty"],
			prev_stage,
			is_last=last,
		)
	except ValueError as exc:
		frappe.throw(str(exc))

	doc.append(
		"extra_entries",
		{
			"department": department,
			"entry_no": 2 + len(extras),
			"work_group": normalized["work_group"],
			"completion_date": normalized["completion_date"],
			"completed_qty": normalized["completed_qty"],
			"issued_qty": normalized["issued_qty"],
			"variance_reason": normalized["variance_reason"],
			"supervisor_signature": normalized["supervisor_signature"],
			"signed_by": frappe.session.user,
			"signed_by_name": frappe.utils.get_fullname(frappe.session.user),
			"signed_on": frappe.utils.now_datetime(),
		},
	)
	if last:
		row.stage_status = STAGE_DONE
		_promote_next(ordered_rows, idx)

	doc.flags.allow_stage_transition = True
	doc.save()
	return doc.as_dict()


@frappe.whitelist()
def finish_department(name: str, department: str, variance_reason: str = "") -> dict:
	"""Close a 多行中 department without adding a row; its last row gets the comparison."""
	doc, ordered_rows, idx, row = _load_multi_department(name, department, "完成本部门")

	stage_dicts = _stage_dicts_with_totals(doc, ordered_rows)
	prev_stage = find_previous_completed_stage(stage_dicts, idx)
	try:
		result = validate_department_finish(
			stage_dicts[idx]["completed_qty"], int(doc.order_qty or 0), prev_stage, variance_reason
		)
	except ValueError as exc:
		frappe.throw(str(exc))

	extras = _entries_by_department(doc).get(department, [])
	last_row = extras[-1] if extras else row
	if result["variance_reason"]:
		last_row.variance_reason = result["variance_reason"]
	row.stage_status = STAGE_DONE
	_promote_next(ordered_rows, idx)

	doc.flags.allow_stage_transition = True
	doc.save()
	return doc.as_dict()


@frappe.whitelist()
def approve_order(name: str, signature_url: str) -> dict:
	doc = frappe.get_doc("Completion Order", name, for_update=True)
	doc.check_permission("write")

	if not can_approve_or_return(frappe.get_roles()):
		frappe.throw(_("仅完工单审批经理（Completion Manager）可执行审批签字"), frappe.PermissionError)

	if doc.overall_status != STATUS_PENDING_APPROVAL:
		frappe.throw(_("当前状态为【{0}】，需全部适用部门完工且处于待经理审批状态方能审批").format(doc.overall_status))

	sig = (signature_url or "").strip()
	if not sig:
		frappe.throw(_("经理审批必须先完成签名"))

	doc.manager_signature = sig
	doc.approved_by = frappe.session.user
	doc.approved_by_name = frappe.utils.get_fullname(frappe.session.user)
	doc.approved_on = frappe.utils.now_datetime()

	doc.flags.allow_stage_transition = True
	doc.save()
	return doc.as_dict()


@frappe.whitelist()
def return_order(name: str, target_department: str, return_reason: str) -> dict:
	doc = frappe.get_doc("Completion Order", name, for_update=True)
	doc.check_permission("write")

	if not can_approve_or_return(frappe.get_roles()):
		frappe.throw(_("仅完工单审批经理（Completion Manager）可执行退回操作"), frappe.PermissionError)

	if doc.overall_status == STATUS_COMPLETED:
		frappe.throw(_("完工单已最终审批完成，不可退回"))

	reason = (return_reason or "").strip()
	if not reason:
		frappe.throw(_("退回修改必须填写退回原因"))

	stage_dicts = [r.as_dict() for r in doc.stages]
	try:
		updated = apply_manager_return(stage_dicts, target_department)
	except ValueError as exc:
		frappe.throw(str(exc))

	for row, new_vals in zip(doc.stages, updated):
		row.stage_status = new_vals["stage_status"]
		row.supervisor_signature = new_vals.get("supervisor_signature") or ""
		row.signed_by = new_vals.get("signed_by") or ""
		row.signed_by_name = new_vals.get("signed_by_name") or ""
		row.signed_on = new_vals.get("signed_on")

	doc.manager_signature = ""
	doc.approved_by = ""
	doc.approved_by_name = ""
	doc.approved_on = None
	doc.return_reason = reason
	doc.returned_department = target_department
	doc.returned_by = frappe.session.user
	doc.returned_on = frappe.utils.now_datetime()

	doc.flags.allow_stage_transition = True
	doc.save()
	return doc.as_dict()


_DATA_IMAGE_URI_RE = re.compile(r"^data:image/(?i:png|jpeg|jpg|webp|gif);base64,[A-Za-z0-9+/=\s]+$")


def _file_url_to_data_uri(file_url: str | None) -> str:
	url = (file_url or "").strip()
	if not url:
		return ""
	if url.startswith("data:"):
		return url if _DATA_IMAGE_URI_RE.fullmatch(url) else ""

	if url.startswith("/private/files/"):
		clean_url = url.split("?", 1)[0]
		files = frappe.get_all("File", filters={"file_url": clean_url}, fields=["name"], limit=1)
		if not files:
			return ""
		file_name = files[0].get("name") if isinstance(files[0], dict) else getattr(files[0], "name", "")
		if not file_name or not frappe.get_doc("File", file_name).has_permission("read"):
			return ""
		base_dir = os.path.realpath(frappe.get_site_path("private", "files"))
		rel = clean_url[len("/private/files/") :]
	elif url.startswith("/files/"):
		base_dir = os.path.realpath(frappe.get_site_path("public", "files"))
		rel = url[len("/files/") :].split("?", 1)[0]
	else:
		return ""

	rel = rel.lstrip("/\\")
	full_path = os.path.realpath(os.path.join(base_dir, rel))
	if not (full_path == base_dir or full_path.startswith(base_dir + os.sep)):
		return ""
	if not os.path.isfile(full_path):
		return ""

	mime, _unused = mimetypes.guess_type(full_path)
	if not mime or not mime.startswith("image/"):
		return ""
	with open(full_path, "rb") as f:
		b64 = base64.b64encode(f.read()).decode("ascii")
	return f"data:{mime};base64,{b64}"


@frappe.whitelist()
def download_a4_pdf(name: str) -> None:
	"""Render single-page self-contained A4 PDF for Completion Order."""
	from frappe.utils.pdf import get_pdf

	doc = frappe.get_doc("Completion Order", name)
	doc.check_permission("read")

	sig_map: dict[str, str] = {}
	for row in [*(doc.stages or []), *(doc.get("extra_entries") or [])]:
		if row.supervisor_signature and row.supervisor_signature not in sig_map:
			sig_map[row.supervisor_signature] = _file_url_to_data_uri(row.supervisor_signature)
	if doc.manager_signature and doc.manager_signature not in sig_map:
		sig_map[doc.manager_signature] = _file_url_to_data_uri(doc.manager_signature)

	body_html = frappe.render_template(
		"completion/completion/print_format/completion_order_a4/completion_order_a4.html",
		{"doc": doc, "sig_map": sig_map},
	)
	full_html = (
		"<!DOCTYPE html><html><head><meta charset=\"utf-8\">"
		f"<title>{frappe.utils.escape_html(doc.name)}</title>"
		f"</head><body>{body_html}</body></html>"
	)
	pdf_bytes = get_pdf(
		full_html,
		options={
			"page-size": "A4",
			"orientation": "Portrait",
			"margin-top": "10mm",
			"margin-right": "10mm",
			"margin-bottom": "10mm",
			"margin-left": "10mm",
			"encoding": "UTF-8",
		},
	)
	frappe.local.response.filename = f"{doc.name}.pdf"
	frappe.local.response.filecontent = pdf_bytes
	frappe.local.response.type = "pdf"
