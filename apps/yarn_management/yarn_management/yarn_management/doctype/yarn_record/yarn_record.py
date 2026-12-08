"""Controller and put-away APIs for Yarn Record."""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.model.document import Document

from yarn_management.domain.constants import (
	DEFECTIVE_YARN_LOCATION,
	QC_NOT_ARRIVED,
	QC_PENDING,
	SHADE_NOT_REQUIRED,
)
from yarn_management.domain.workflow import (
	can_putaway_yarn,
	can_yarn_supervise,
	compute_yarn_receipt_variance,
	compute_yarn_stock_balance,
	derive_yarn_lifecycle_status,
	is_defective_yarn_location,
)
from yarn_management.yarn_management.utils import compute_composition_standards_from_db, fetch_po_snapshot


_INT_MANAGED_FIELDS = (
	"is_stocked",
	"is_closed",
	"received_bags",
	"issued_bags",
	"returned_bags",
	"current_stock_bags",
)
_FLOAT_MANAGED_FIELDS = (
	"received_weight_kg",
	"issued_weight_kg",
	"returned_weight_kg",
	"current_stock_weight_kg",
)
_STR_MANAGED_FIELDS = (
	"qc_status",
	"shelf_location",
	"lifecycle_status",
)


class YarnRecord(Document):
	def validate(self):
		if not self.is_new() and not self.flags.get("allow_system_sync"):
			if frappe.session.user != "Administrator" and "System Manager" not in set(frappe.get_roles()):
				prev = self.get_doc_before_save()
				if prev:
					for fieldname in _INT_MANAGED_FIELDS:
						if int(self.get(fieldname) or 0) != int(prev.get(fieldname) or 0):
							frappe.throw(_("不能直接修改系统维护字段: {0}").format(fieldname), frappe.PermissionError)
					for fieldname in _FLOAT_MANAGED_FIELDS:
						if abs(round(float(self.get(fieldname) or 0.0), 2) - round(float(prev.get(fieldname) or 0.0), 2)) > 1e-6:
							frappe.throw(_("不能直接修改系统维护字段: {0}").format(fieldname), frappe.PermissionError)
					for fieldname in _STR_MANAGED_FIELDS:
						if (self.get(fieldname) or "") != (prev.get(fieldname) or ""):
							frappe.throw(_("不能直接修改系统维护字段: {0}").format(fieldname), frappe.PermissionError)

		if int(self.get("is_shared") or 0):
			# 多款共用: no single PO; style_no mirrors the free-text 共用款号 from the receipt.
			self.production_order = None
			self.style_no = self.get("shared_styles") or self.style_no or ""
		elif self.production_order:
			self.shared_styles = ""
			snap = fetch_po_snapshot(self.production_order)
			for key in ("style_no", "customer", "factory", "order_qty", "route_process", "delivery_date"):
				self.set(key, snap.get(key))
		# Missing PO on a non-shared record is caught by production_order's mandatory_depends_on.

		if self.composition_json:
			try:
				std = compute_composition_standards_from_db(
					self.composition_json,
					self.composition_summary or "",
					fiber_standards_map=self.flags.get("fiber_standards_map"),
				)
				if std.get("composition_text"):
					self.composition_summary = std["composition_text"]
				self.standard_regain_pct = std.get("standard_regain_pct") or 0.0
				self.standard_moisture_pct = std.get("standard_moisture_pct") or 0.0
			except ValueError:
				pass

		var = compute_yarn_receipt_variance(
			self.doc_bags,
			self.doc_weight_kg,
			self.received_bags,
			self.received_weight_kg,
		)
		self.bags_variance = var["bags_variance"]
		self.weight_variance_kg = var["weight_variance_kg"]

		if float(self.received_weight_kg or 0.0) <= 0:
			self.qc_status = QC_NOT_ARRIVED
		elif self.qc_status in ("", None, QC_NOT_ARRIVED):
			self.qc_status = QC_PENDING

		if not self.shade_card_status:
			self.shade_card_status = SHADE_NOT_REQUIRED

		bal = compute_yarn_stock_balance(
			self.received_bags,
			self.issued_bags,
			self.returned_bags,
			self.received_weight_kg,
			self.issued_weight_kg,
			self.returned_weight_kg,
		)
		self.current_stock_bags = bal["current_stock_bags"]
		self.current_stock_weight_kg = bal["current_stock_weight_kg"]
		self.lifecycle_status = derive_yarn_lifecycle_status(
			self.received_weight_kg,
			self.qc_status,
			self.is_stocked,
			self.issued_weight_kg,
			self.returned_weight_kg,
			self.is_closed,
		)


def _parse_names(record_names) -> list[str]:
	if isinstance(record_names, str):
		text = record_names.strip()
		if text.startswith("["):
			return [str(x) for x in json.loads(text) if x]
		return [text] if text else []
	if isinstance(record_names, (list, tuple)):
		return [str(x) for x in record_names if x]
	return []


def _validate_shelf_location(shelf_location: str) -> str:
	loc = (shelf_location or "").strip()
	if not loc:
		frappe.throw(_("请选择货架位置 / Please select a shelf location"))
	if is_defective_yarn_location(loc):
		frappe.throw(_("【{0}】仅用于隔离存放不合格纱线，合格品请选择正常生产货位").format(DEFECTIVE_YARN_LOCATION))
	is_active = frappe.db.get_value("Yarn Shelf Location", loc, "is_active")
	if is_active is None:
		frappe.throw(_("未找到纱线货架位置: {0}").format(loc))
	if not int(is_active or 0):
		frappe.throw(_("纱线货架位置 {0} 未启用，请选择其他位置").format(loc))
	return loc


@frappe.whitelist()
def putaway_yarn_records(record_names, shelf_location: str) -> dict:
	if not can_yarn_supervise(frappe.get_roles()):
		frappe.throw(_("仅纱线仓库主管可执行纱线入库上架"), frappe.PermissionError)

	names = _parse_names(record_names)
	if not names:
		frappe.throw(_("请至少选择一条待入库纱线记录"))

	loc = _validate_shelf_location(shelf_location)
	today_str = frappe.utils.today()
	user_id = frappe.session.user
	user_name = frappe.utils.get_fullname(user_id)

	updated: list[str] = []
	for name in names:
		doc = frappe.get_doc("Yarn Record", name)
		doc.check_permission("write")
		ok, reason = can_putaway_yarn(doc.received_weight_kg, doc.qc_status, doc.is_closed)
		if not ok:
			frappe.throw(_("{0}（{1}）：{2}").format(doc.composition_summary, doc.name, reason))

		doc.is_stocked = 1
		doc.shelf_location = loc
		doc.putaway_date = doc.putaway_date or today_str
		doc.putaway_by = user_id
		doc.putaway_by_name = user_name
		doc.flags.allow_system_sync = True
		doc.save()
		updated.append(doc.name)

	return {"updated": updated, "shelf_location": loc}


@frappe.whitelist()
def relocate_yarn_record(name: str, shelf_location: str) -> dict:
	if not can_yarn_supervise(frappe.get_roles()):
		frappe.throw(_("仅纱线仓库主管可调整货架位置"), frappe.PermissionError)

	doc = frappe.get_doc("Yarn Record", name)
	doc.check_permission("write")
	if not int(doc.is_stocked or 0):
		frappe.throw(_("该纱线尚未入库，请先执行入库"))
	if int(doc.is_closed or 0):
		frappe.throw(_("该纱线已结案，不能调整货位"))

	loc = _validate_shelf_location(shelf_location)
	doc.shelf_location = loc
	doc.flags.allow_system_sync = True
	doc.save()
	return doc.as_dict()
