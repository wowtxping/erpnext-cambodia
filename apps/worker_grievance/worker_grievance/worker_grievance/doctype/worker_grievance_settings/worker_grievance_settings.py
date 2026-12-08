from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document

LIMITS = {
	"max_attachment_mb": (1, 20),
	"max_attachments": (1, 10),
	"lookup_limit_per_minute": (1, 600),
	"lookup_limit_per_hour": (1, 6000),
	"submit_limit_per_hour": (1, 600),
	"message_limit_per_hour": (1, 600),
}


class WorkerGrievanceSettings(Document):
	def validate(self) -> None:
		for fieldname, (low, high) in LIMITS.items():
			value = self.get(fieldname)
			if value is None:
				continue
			if value < low or value > high:
				frappe.throw(
					_("{0} must be between {1} and {2}").format(
						_(self.meta.get_label(fieldname)), low, high
					),
					frappe.ValidationError,
				)
