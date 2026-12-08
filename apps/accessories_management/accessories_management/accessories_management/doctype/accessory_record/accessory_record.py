"""Controller and putaway APIs for Accessory Record."""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.model.document import Document

from accessories_management.accessories_management.utils import fetch_po_snapshot
from accessories_management.domain.constants import DEFECTIVE_CABINET_LOCATION, QC_NOT_ARRIVED, QC_PENDING, TRIM_NOT_CREATED
from accessories_management.domain.workflow import (
	can_putaway_record,
	can_supervise,
	compute_receipt_variance,
	compute_stock_balance,
	derive_lifecycle_status,
	is_defective_cabinet_location,
)


SYSTEM_MANAGED_STR_FIELDS = (
	"qc_status",
	"trim_card_status",
	"shelf_location",
	"lifecycle_status",
)
SYSTEM_MANAGED_INT_FIELDS = (
	"is_stocked",
	"received_qty",
	"issued_qty",
	"returned_qty",
	"current_stock_qty",
	"is_closed",
)


class AccessoryRecord(Document):
	def validate(self):
		prev = self.get_doc_before_save() if not self.is_new() else None
		if prev and not self.flags.get("allow_system_sync"):
			roles = set(frappe.get_roles())
			user = getattr(getattr(frappe, "session", None), "user", None)
			if not ({"System Manager", "Administrator"} & roles) and user != "Administrator":
				for fieldname in SYSTEM_MANAGED_STR_FIELDS:
					if (self.get(fieldname) or "") != (prev.get(fieldname) or ""):
						frappe.throw(
							_("系统托管字段【{0}】不可直接修改，请通过对应业务流程操作").format(fieldname),
							frappe.PermissionError,
						)
				for fieldname in SYSTEM_MANAGED_INT_FIELDS:
					if int(self.get(fieldname) or 0) != int(prev.get(fieldname) or 0):
						frappe.throw(
							_("系统托管字段【{0}】不可直接修改，请通过对应业务流程操作").format(fieldname),
							frappe.PermissionError,
						)

		if self.production_order:
			snap = fetch_po_snapshot(self.production_order)
			for key in ("style_no", "customer", "factory", "order_qty", "route_process", "delivery_date"):
				self.set(key, snap.get(key))

		if self.accessory_type and not self.accessory_category:
			self.accessory_category = (
				frappe.db.get_value("Accessory Type", self.accessory_type, "category") or ""
			)

		var = compute_receipt_variance(self.doc_qty, self.received_qty)
		self.variance_qty = var["variance_qty"]

		if int(self.received_qty or 0) <= 0:
			self.qc_status = QC_NOT_ARRIVED
		elif self.qc_status in ("", None, QC_NOT_ARRIVED):
			self.qc_status = QC_PENDING

		if not self.trim_card_status:
			self.trim_card_status = TRIM_NOT_CREATED

		self.current_stock_qty = compute_stock_balance(
			self.received_qty,
			self.issued_qty,
			self.returned_qty,
		)
		self.lifecycle_status = derive_lifecycle_status(
			self.received_qty,
			self.qc_status,
			self.trim_card_status,
			self.is_stocked,
			self.issued_qty,
			self.returned_qty,
			self.is_closed,
		)


def _parse_record_names(record_names) -> list[str]:
	if isinstance(record_names, str):
		text = record_names.strip()
		if text.startswith("["):
			parsed = json.loads(text)
			return [str(x) for x in parsed if x]
		return [text] if text else []
	if isinstance(record_names, (list, tuple)):
		return [str(x) for x in record_names if x]
	return []


def _validate_shelf_location(shelf_location: str) -> str:
	loc = (shelf_location or "").strip()
	if not loc:
		frappe.throw(_("请选择货架位置 / Please select a shelf location"))
	if is_defective_cabinet_location(loc):
		frappe.throw(_("【{0}】仅用于存放不合格辅料，合格品请选择正常生产货位").format(DEFECTIVE_CABINET_LOCATION))
	is_active = frappe.db.get_value("Accessory Shelf Location", loc, "is_active")
	if is_active is None:
		frappe.throw(_("未找到货架位置: {0}").format(loc))
	if not int(is_active or 0):
		frappe.throw(_("货架位置 {0} 未启用，请选择其他位置").format(loc))
	return loc


@frappe.whitelist()
def putaway_records(record_names, shelf_location: str) -> dict:
	if not can_supervise(frappe.get_roles()):
		frappe.throw(_("仅辅料仓库主管可执行辅料入库上架"), frappe.PermissionError)

	names = _parse_record_names(record_names)
	if not names:
		frappe.throw(_("请至少选择一条待入库辅料记录"))

	loc = _validate_shelf_location(shelf_location)
	today_str = frappe.utils.today()
	user_id = frappe.session.user
	user_name = frappe.utils.get_fullname(user_id)

	updated: list[str] = []
	for name in names:
		doc = frappe.get_doc("Accessory Record", name)
		doc.check_permission("write")
		ok, reason = can_putaway_record(
			doc.received_qty,
			doc.qc_status,
			doc.trim_card_status,
			doc.is_closed,
		)
		if not ok:
			frappe.throw(_("{0}（{1}）：{2}").format(doc.accessory_type, doc.name, reason))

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
def relocate_record(name: str, shelf_location: str) -> dict:
	if not can_supervise(frappe.get_roles()):
		frappe.throw(_("仅辅料仓库主管可调整货架位置"), frappe.PermissionError)

	doc = frappe.get_doc("Accessory Record", name)
	doc.check_permission("write")
	if not int(doc.is_stocked or 0):
		frappe.throw(_("该辅料尚未入库，请先执行入库"))
	if int(doc.is_closed or 0):
		frappe.throw(_("该辅料已结案，不能调整货位"))

	loc = _validate_shelf_location(shelf_location)
	doc.shelf_location = loc
	doc.flags.allow_system_sync = True
	doc.save()
	return doc.as_dict()
