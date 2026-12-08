from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document

from worker_grievance.constants import (
	STATUS_CLOSED,
	STATUS_PENDING,
	STATUSES,
	SYSTEM_USER,
)
from worker_grievance.domain.validation import InvalidInput, clean_category, clean_content


class WorkerGrievance(Document):
	def before_insert(self) -> None:
		# Defence in depth: even if a future caller forgets anonymous_identity(),
		# the record never points at the signed-in reporter.
		self.owner = SYSTEM_USER
		self.modified_by = SYSTEM_USER
		self.status = STATUS_PENDING
		if not self.received_on:
			self.received_on = frappe.utils.now_datetime()

	def validate(self) -> None:
		try:
			self.content = clean_content(self.content)
			self.category = clean_category(self.category)
		except InvalidInput as exc:
			frappe.throw(_(str(exc)), frappe.ValidationError)

		if self.status not in STATUSES:
			frappe.throw(_("Invalid status"), frappe.ValidationError)

		code_hash = (self.query_code_hash or "").strip()
		if len(code_hash) != 64 or any(char not in "0123456789abcdef" for char in code_hash):
			frappe.throw(_("Query code hash is missing or invalid"), frappe.ValidationError)

	def before_save(self) -> None:
		if self.status == STATUS_CLOSED:
			if not self.closed_on:
				self.closed_on = frappe.utils.today()
		else:
			# Reopening a case must not leave a stale closure date behind.
			self.closed_on = None
