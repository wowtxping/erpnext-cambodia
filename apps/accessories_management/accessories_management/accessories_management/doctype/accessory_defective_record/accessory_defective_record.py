"""Controller for Accessory Defective Record (sporadic defective trims in 不合格辅料柜)."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document

from accessories_management.accessories_management.utils import fetch_po_snapshot
from accessories_management.domain.constants import DEFECTIVE_CABINET_LOCATION
from accessories_management.domain.workflow import validate_defective_entry


class AccessoryDefectiveRecord(Document):
	def validate(self):
		if self.production_order:
			snap = fetch_po_snapshot(self.production_order)
			self.style_no = snap.get("style_no") or ""
			self.customer = snap.get("customer") or ""

		if self.accessory_type and not self.uom:
			self.uom = frappe.db.get_value("Accessory Type", self.accessory_type, "default_uom") or "PCS"

		try:
			validated = validate_defective_entry(self.defective_qty, DEFECTIVE_CABINET_LOCATION)
		except ValueError as exc:
			frappe.throw(str(exc))

		self.defective_qty = validated["defective_qty"]
		self.storage_location = DEFECTIVE_CABINET_LOCATION

		if not self.found_date:
			self.found_date = frappe.utils.today()
		if not self.source_type:
			self.source_type = "零星发现"
		if not self.disposition_status:
			self.disposition_status = "待处理"
		if not self.recorded_by:
			self.recorded_by = frappe.session.user
			self.recorded_by_name = frappe.utils.get_fullname(frappe.session.user)
