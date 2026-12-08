"""Controller and rate-locking API for Production Piece Cost."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, now_datetime

from knitwear_piece_rate.domain.pricing import (
	DomainValidationError,
	PROCESSES,
	STATE_APPROVED,
	WORK_MODES,
	compute_estimated_fee,
	normalize_text,
	select_effective_rate,
)


def _load_po_snapshot(production_order: str) -> dict:
	po = frappe.db.get_value(
		"Production Order",
		production_order,
		["factory", "customer", "style_no", "qty"],
		as_dict=True,
	)
	if not po:
		frappe.throw(_("生产单 {0} 不存在").format(production_order))
	return po


def _find_matching_rate(
	*,
	factory: str,
	customer: str,
	style_no: str,
	stage_process: str,
	work_mode: str,
	supplier: str | None,
	pricing_date,
) -> dict | None:
	candidates = frappe.get_all(
		"Style Piece Rate Approval",
		filters={
			"docstatus": 1,
			"workflow_state": STATE_APPROVED,
			"style_no": style_no,
			"stage_process": stage_process,
		},
		fields=[
			"name",
			"factory",
			"customer",
			"style_no",
			"stage_process",
			"work_mode",
			"supplier",
			"rate_uom",
			"currency",
			"unit_price",
			"effective_date",
			"version_no",
			"workflow_state",
			"docstatus",
			"approved_on",
			"creation",
		],
	)
	return select_effective_rate(
		candidates,
		factory=factory,
		customer=customer,
		style_no=style_no,
		process=stage_process,
		work_mode=work_mode,
		supplier=supplier,
		pricing_date=pricing_date,
	)


def _clear_locked_fields(doc: Document) -> None:
	doc.rate_approval = None
	doc.rate_version = None
	doc.locked_effective_date = None
	doc.rate_uom = None
	doc.currency = "USD"
	doc.locked_unit_price = 0
	doc.estimated_processing_fee = 0


def _lock_rate_snapshot(doc: Document) -> None:
	po = _load_po_snapshot(doc.production_order)
	doc.factory = normalize_text(po.get("factory"))
	doc.customer = normalize_text(po.get("customer"))
	doc.style_no = normalize_text(po.get("style_no"))
	doc.po_qty = int(po.get("qty") or 0)

	if not doc.style_no:
		frappe.throw(_("生产单 {0} 缺少客人款号，无法取价").format(doc.production_order))

	doc.batch_no = normalize_text(doc.batch_no)
	if not doc.batch_no:
		frappe.throw(_("生产批次不能为空"))

	if doc.stage_process not in PROCESSES:
		frappe.throw(_("工序必须为 织机 / 缝盘 / 后整"))
	if doc.work_mode not in WORK_MODES:
		frappe.throw(_("组别必须为有效候选组别"))
	doc.supplier = None

	dup_rows = frappe.qb.get_query(
		"Production Piece Cost",
		filters={
			"name": ["!=", doc.name or ""],
			"docstatus": ["!=", 2],
			"production_order": doc.production_order,
			"stage_process": doc.stage_process,
			"batch_no": doc.batch_no,
		},
		fields=["name"],
		for_update=True,
		ignore_permissions=True,
	).run(as_dict=True)
	dup = dup_rows[0]["name"] if dup_rows else None
	if dup:
		frappe.throw(
			_("生产单 {0} 的工序「{1}」批次「{2}」已存在计件成本单 {3}，请勿重复核算").format(
				doc.production_order, doc.stage_process, doc.batch_no, dup
			),
			frappe.DuplicateEntryError,
		)

	try:
		chosen = _find_matching_rate(
			factory=doc.factory,
			customer=doc.customer,
			style_no=doc.style_no,
			stage_process=doc.stage_process,
			work_mode=doc.work_mode,
			supplier=doc.supplier,
			pricing_date=doc.pricing_date,
		)
	except DomainValidationError as exc:
		_clear_locked_fields(doc)
		frappe.throw(str(exc))

	if not chosen:
		_clear_locked_fields(doc)
		frappe.throw(
			_("缺价提示：未找到【{0} / {1} / {2}】在取价日 {3} 已批准且已生效的单价，缺价不可按零计算。").format(
				doc.style_no, doc.stage_process, doc.work_mode, doc.pricing_date
			)
		)

	try:
		fee = compute_estimated_fee(doc.planned_qty, chosen["unit_price"], chosen.get("rate_uom"))
	except DomainValidationError as exc:
		_clear_locked_fields(doc)
		frappe.throw(str(exc))

	doc.rate_approval = chosen["name"]
	doc.rate_version = int(chosen.get("version_no") or 1)
	doc.locked_effective_date = chosen.get("effective_date")
	doc.rate_uom = chosen.get("rate_uom")
	doc.currency = chosen.get("currency") or "USD"
	doc.locked_unit_price = flt(chosen["unit_price"], 4)
	doc.estimated_processing_fee = flt(fee, 2)


class ProductionPieceCost(Document):
	def validate(self):
		if self.docstatus == 0:
			_lock_rate_snapshot(self)

	def before_submit(self):
		# Re-resolve once right at lock time so draft lock always reflects effective rate on pricing_date,
		# after which docstatus=1 permanently freezes the rate snapshot against future adjustments.
		_lock_rate_snapshot(self)
		self.locked_by = frappe.session.user
		self.locked_on = now_datetime()

		if self.po_qty and self.po_qty > 0:
			other_qty = frappe.db.sql(
				"""
				SELECT COALESCE(SUM(planned_qty), 0)
				FROM `tabProduction Piece Cost`
				WHERE production_order = %s AND stage_process = %s AND docstatus != 2 AND name != %s
				""",
				(self.production_order, self.stage_process, self.name or ""),
			)[0][0]
			total_qty = flt(other_qty) + flt(self.planned_qty)
			if total_qty > flt(self.po_qty):
				frappe.msgprint(
					_("提示：生产单 {0} 工序「{1}」累计计划计价数量 {2} 大于生产单数量 {3}。").format(
						self.production_order, self.stage_process, total_qty, self.po_qty
					),
					indicator="orange",
					alert=True,
				)


@frappe.whitelist()
def preview_piece_rate(
	production_order: str,
	stage_process: str,
	work_mode: str,
	pricing_date: str,
	supplier: str | None = None,
	planned_qty: float | str | None = None,
) -> dict:
	"""Read-only helper for client UI to preview the matching approved rate before saving."""
	if not frappe.has_permission("Production Piece Cost", "read"):
		frappe.throw(_("没有生产计件成本查看权限"), frappe.PermissionError)

	if not (production_order and stage_process and work_mode and pricing_date):
		return {"found": False, "reason": "incomplete"}

	po = frappe.db.get_value(
		"Production Order",
		production_order,
		["factory", "customer", "style_no", "qty"],
		as_dict=True,
	)
	if not po or not normalize_text(po.get("style_no")):
		return {"found": False, "reason": "missing_style"}

	try:
		chosen = _find_matching_rate(
			factory=normalize_text(po.get("factory")),
			customer=normalize_text(po.get("customer")),
			style_no=normalize_text(po.get("style_no")),
			stage_process=normalize_text(stage_process),
			work_mode=normalize_text(work_mode),
			supplier="",
			pricing_date=pricing_date,
		)
	except DomainValidationError as exc:
		return {"found": False, "reason": "validation", "message": str(exc)}

	if not chosen:
		return {
			"found": False,
			"reason": "not_found",
			"message": _("未找到该口径在取价日 {0} 已批准且已生效的单价（缺价不可按零计算）").format(pricing_date),
		}

	fee = 0.0
	if planned_qty and flt(planned_qty) > 0:
		try:
			fee = compute_estimated_fee(planned_qty, chosen["unit_price"], chosen.get("rate_uom"))
		except DomainValidationError as exc:
			return {"found": False, "reason": "validation", "message": str(exc)}

	return {
		"found": True,
		"rate_approval": chosen["name"],
		"rate_version": int(chosen.get("version_no") or 1),
		"locked_effective_date": str(chosen.get("effective_date") or ""),
		"rate_uom": chosen.get("rate_uom"),
		"currency": chosen.get("currency") or "USD",
		"locked_unit_price": flt(chosen["unit_price"], 4),
		"estimated_processing_fee": flt(fee, 2),
	}
