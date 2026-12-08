import frappe
from frappe import _
from frappe.model.document import Document

from transit_warehouse.domain.rules import STAGES


class TransitProcess(Document):
	def validate(self):
		self.process_name = (self.process_name or "").strip()
		if not self.process_name:
			frappe.throw(_("请填写工序名称"))
		if self.stage and self.stage not in STAGES:
			frappe.throw(_("区域只能是织机、缝盘或后整"))
