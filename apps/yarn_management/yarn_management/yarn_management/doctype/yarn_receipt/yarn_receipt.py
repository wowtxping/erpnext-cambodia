"""Controller and APIs for Yarn Receipt (composition blend + per-dye-lot receiving)."""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.model.document import Document

from yarn_management.domain.constants import (
	NYLON_COMPOSITION_JSON,
	NYLON_COMPOSITION_SUMMARY,
	QC_NOT_ARRIVED,
	QC_PENDING,
	RECEIPT_CONFIRMED,
	RECEIPT_DRAFT,
	SHADE_NOT_REQUIRED,
	SHADE_PENDING,
)
from yarn_management.domain.workflow import (
	can_yarn_supervise,
	compute_yarn_receipt_variance,
	detect_multi_dye_lots,
)
from yarn_management.yarn_management.utils import (
	compute_composition_standards_from_db,
	fetch_po_snapshot,
	get_active_fiber_standards_map,
)


def _sync_multi_lot_flags(production_order: str) -> None:
	records = frappe.get_all(
		"Yarn Record",
		filters={"production_order": production_order, "is_closed": 0},
		fields=["name", "production_order", "color_name", "dye_lot", "requires_shade_card", "shade_lot_card", "shade_card_status"],
		limit_page_length=500,
	)
	multi_keys = {
		(po, color.casefold())
		for po, color in detect_multi_dye_lots(records)
	}
	for rec in records:
		key = ((rec.get("production_order") or "").strip(), (rec.get("color_name") or "").strip().casefold())
		needs_card = 1 if key in multi_keys else 0
		if needs_card and not int(rec.get("requires_shade_card") or 0):
			updates = {"requires_shade_card": 1}
			if not rec.get("shade_lot_card") and rec.get("shade_card_status") in ("", None, SHADE_NOT_REQUIRED):
				updates["shade_card_status"] = SHADE_PENDING
			frappe.db.set_value("Yarn Record", rec["name"], updates, update_modified=False)


class YarnReceipt(Document):
	def validate(self):
		self._apply_style_source()

		prev = self.get_doc_before_save() if not self.is_new() else None
		if prev and prev.receipt_status == RECEIPT_CONFIRMED and not self.flags.get("allow_confirm_transition"):
			if "System Manager" not in set(frappe.get_roles()):
				frappe.throw(_("该纱线接收单已确认生成纱线记录，不能直接修改"), frappe.PermissionError)

		std_map = get_active_fiber_standards_map() if (
			self.composition_json or any(row.composition_json for row in self.items or [])
		) else None

		if self.composition_json:
			try:
				std = compute_composition_standards_from_db(
					self.composition_json,
					self.composition_summary or "",
					fiber_standards_map=std_map,
				)
				if std.get("composition_text"):
					self.composition_summary = std["composition_text"]
			except ValueError as exc:
				frappe.throw(str(exc))

		prev_comp_json = (prev.composition_json or "").strip() if prev else ""
		prev_comp_summary = (prev.composition_summary or "").strip() if prev else ""
		prev_yarn_count = (prev.yarn_count or "").strip() if prev else ""

		for row in self.items or []:
			row_comp_json = (row.composition_json or "").strip()
			row_comp_summary = (row.composition_summary or "").strip()
			is_nylon = bool(int(row.get("is_nylon") or 0))
			if is_nylon:
				# 尼龙行：成分固定 100% 锦纶，支数/规格按行自己填，不跟表头。
				# 必填只有颜色、实收包数、实收重量；批号、色号、资料数、规格都选填。
				row.composition_json = NYLON_COMPOSITION_JSON
				row.composition_summary = NYLON_COMPOSITION_SUMMARY
				if not (row.color_name or "").strip():
					frappe.throw(_("尼龙第 {0} 行请填写颜色").format(row.idx))
				if int(row.received_bags or 0) <= 0 or float(row.received_weight_kg or 0) <= 0:
					frappe.throw(_("尼龙（{0}）请填写实收包数和实收重量").format(row.color_name))
			elif (
				(not row_comp_json and not row_comp_summary)
				or (prev_comp_json and row_comp_json == prev_comp_json)
				or (prev_comp_summary and row_comp_summary == prev_comp_summary)
			):
				if self.composition_json:
					row.composition_json = self.composition_json
				row.composition_summary = self.composition_summary or ""
			if not is_nylon and (not (row.yarn_count or "").strip() or (prev_yarn_count and (row.yarn_count or "").strip() == prev_yarn_count)):
				row.yarn_count = self.yarn_count or ""
			if row.composition_json:
				try:
					row_std = compute_composition_standards_from_db(
						row.composition_json,
						row.composition_summary or "",
						fiber_standards_map=std_map,
					)
					if row_std.get("composition_text"):
						row.composition_summary = row_std["composition_text"]
				except ValueError as exc:
					frappe.throw(str(exc))

			try:
				var = compute_yarn_receipt_variance(
					row.doc_bags,
					row.doc_weight_kg,
					row.received_bags,
					row.received_weight_kg,
				)
			except ValueError as exc:
				frappe.throw(str(exc))
			row.doc_bags = int(row.doc_bags or 0)
			row.doc_weight_kg = round(float(row.doc_weight_kg or 0.0), 2)
			row.received_bags = int(row.received_bags or 0)
			row.received_weight_kg = round(float(row.received_weight_kg or 0.0), 2)
			row.bags_variance = var["bags_variance"]
			row.weight_variance_kg = var["weight_variance_kg"]
			row.variance_status = var["variance_status"]

		if not self.receipt_status:
			self.receipt_status = RECEIPT_DRAFT

	def _apply_style_source(self) -> None:
		"""多款共用: free-text styles + manually chosen customer; otherwise copy the PO snapshot."""
		if int(self.get("is_shared") or 0):
			self.shared_styles = normalize_shared_styles(self.get("shared_styles"))
			if not self.shared_styles:
				frappe.throw(_("已勾选多款共用，请输入共用的生产单 / 款号"))
			if not self.customer:
				frappe.throw(_("多款共用请先选择客户"))
			self.production_order = None
			self.style_no = self.shared_styles
			for key in ("order_qty", "route_process", "delivery_date"):
				self.set(key, None)
			return
		self.shared_styles = ""
		if not self.production_order:
			frappe.throw(_("请选择生产单 / 款号，或勾选多款共用"))
		snap = fetch_po_snapshot(self.production_order)
		for key in ("style_no", "customer", "factory", "order_qty", "route_process", "delivery_date"):
			self.set(key, snap.get(key))


def normalize_shared_styles(text: str | None) -> str:
	"""Collapse whitespace in the free-text 共用款号 and cap it at the Data field length."""
	return " ".join((text or "").split())[:140]


def receipt_style_snapshot(doc) -> dict:
	"""Style fields to copy onto Yarn Records created from this receipt."""
	if int(doc.get("is_shared") or 0):
		return {
			"production_order": None,
			"is_shared": 1,
			"shared_styles": doc.get("shared_styles") or "",
			"style_no": doc.get("shared_styles") or "",
			"customer": doc.get("customer") or "",
			"factory": doc.get("factory") or "",
			"order_qty": 0,
			"route_process": "",
			"delivery_date": None,
		}
	snap = fetch_po_snapshot(doc.get("production_order"))
	return {
		"production_order": doc.get("production_order"),
		"is_shared": 0,
		"shared_styles": "",
		"style_no": snap.get("style_no") or "",
		"customer": snap.get("customer") or "",
		"factory": snap.get("factory") or "",
		"order_qty": snap.get("order_qty") or 0,
		"route_process": snap.get("route_process") or "",
		"delivery_date": snap.get("delivery_date"),
	}


@frappe.whitelist()
def get_production_order_info(production_order: str = "") -> dict:
	"""PO snapshot + fiber standards for the receipt panel. Empty PO (多款共用) → standards only."""
	frappe.has_permission("Yarn Record", "read", throw=True)
	standards = list(get_active_fiber_standards_map().values())
	standards.sort(key=lambda x: (int(x.get("sort_order") or 100), x.get("fiber_name") or ""))
	if not production_order:
		return {"po": None, "fiber_standards": standards, "existing_records": []}
	frappe.has_permission("Production Order", "read", production_order, throw=True)
	snap = fetch_po_snapshot(production_order)
	existing = frappe.get_all(
		"Yarn Record",
		filters={"production_order": production_order, "is_closed": 0},
		fields=["name", "color_name", "dye_lot", "yarn_count", "composition_summary", "received_weight_kg", "qc_status"],
		order_by="creation asc",
		limit_page_length=200,
	)
	return {
		"po": snap,
		"fiber_standards": standards,
		"existing_records": existing,
	}


@frappe.whitelist()
def confirm_yarn_receipt(name: str) -> dict:
	doc = frappe.get_doc("Yarn Receipt", name)
	doc.check_permission("write")

	if not can_yarn_supervise(frappe.get_roles()):
		frappe.throw(_("仅纱线仓库主管可执行确认接收"), frappe.PermissionError)
	if doc.receipt_status == RECEIPT_CONFIRMED:
		frappe.throw(_("该接收单已确认过，请勿重复生成纱线记录"))
	if not (doc.items or []):
		frappe.throw(_("请至少添加一条分缸号收货明细"))

	if doc.production_order:
		frappe.db.get_value("Production Order", doc.production_order, for_update=True)
	style = receipt_style_snapshot(doc)
	std_map = get_active_fiber_standards_map()
	created_names: list[str] = []

	for row in doc.items:
		comp_json = (row.composition_json or doc.composition_json or "").strip()
		comp_summary = (row.composition_summary or doc.composition_summary or "").strip()
		if not comp_summary and not comp_json:
			frappe.throw(_("请先选择或填写纱线成分"))
		try:
			std = compute_composition_standards_from_db(
				comp_json,
				comp_summary,
				fiber_standards_map=std_map,
			)
		except ValueError as exc:
			frappe.throw(str(exc))

		comp_summary = std.get("composition_text") or comp_summary
		rec_weight = round(float(row.received_weight_kg or 0.0), 2)
		rec_bags = int(row.received_bags or 0)

		rec = frappe.get_doc(
			{
				"doctype": "Yarn Record",
				**style,
				"receipt_date": doc.receipt_date or frappe.utils.today(),
				"source_receipt": doc.name,
				"composition_summary": comp_summary,
				"composition_json": comp_json,
				"yarn_count": ((row.yarn_count or "") if int(row.get("is_nylon") or 0) else (row.yarn_count or doc.yarn_count or "")).strip(),
				"color_name": (row.color_name or "").strip(),
				"color_code": (row.color_code or "").strip(),
				# Yarn Record 的缸号必填；尼龙没填批号时记 "-"。
				"dye_lot": (row.dye_lot or "").strip() or ("-" if int(row.get("is_nylon") or 0) else ""),
				"standard_regain_pct": std.get("standard_regain_pct") or 0.0,
				"standard_moisture_pct": std.get("standard_moisture_pct") or 0.0,
				"doc_bags": int(row.doc_bags or 0),
				"doc_weight_kg": round(float(row.doc_weight_kg or 0.0), 2),
				"received_bags": rec_bags,
				"received_weight_kg": rec_weight,
				"issued_bags": 0,
				"issued_weight_kg": 0.0,
				"returned_bags": 0,
				"returned_weight_kg": 0.0,
				"qc_status": QC_PENDING if rec_weight > 0 else QC_NOT_ARRIVED,
				"shade_card_status": SHADE_NOT_REQUIRED,
				"is_stocked": 0,
				"is_closed": 0,
				"remarks": row.remarks or "",
			}
		)
		rec.flags.allow_system_sync = True
		rec.flags.fiber_standards_map = std_map
		rec.insert(ignore_permissions=True)
		row.yarn_record = rec.name
		created_names.append(rec.name)

	if doc.production_order:
		_sync_multi_lot_flags(doc.production_order)

	doc.receipt_status = RECEIPT_CONFIRMED
	doc.received_by = frappe.session.user
	doc.received_by_name = frappe.utils.get_fullname(frappe.session.user)
	doc.confirmed_on = frappe.utils.now_datetime()
	doc.flags.allow_confirm_transition = True
	doc.save()

	return {"doc": doc.as_dict(), "records": created_names}
