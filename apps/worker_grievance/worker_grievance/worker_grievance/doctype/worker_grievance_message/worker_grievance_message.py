from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document

from worker_grievance.constants import (
	DIRECTION_COMPLIANCE,
	DIRECTION_WORKER,
	DIRECTIONS,
	SYSTEM_USER,
)
from worker_grievance.domain.validation import InvalidInput, clean_content


class WorkerGrievanceMessage(Document):
	def before_insert(self) -> None:
		# Worker messages are inserted inside anonymous_identity() and are owned by
		# the role-less intake user. Compliance replies keep the officer's identity
		# for internal audit but are never returned by the public API.
		if frappe.session.user == SYSTEM_USER:
			self.owner = SYSTEM_USER
			self.modified_by = SYSTEM_USER
			self.direction = DIRECTION_WORKER
			self.author_user = None
		else:
			self.direction = DIRECTION_COMPLIANCE
			self.author_user = frappe.session.user

		if not self.sent_on:
			self.sent_on = frappe.utils.now_datetime()

	def validate(self) -> None:
		try:
			self.content = clean_content(self.content)
		except InvalidInput as exc:
			frappe.throw(_(str(exc)), frappe.ValidationError)

		if self.direction not in DIRECTIONS:
			frappe.throw(_("Invalid message direction"), frappe.ValidationError)

		if self.direction == DIRECTION_WORKER:
			self.author_user = None
			self.owner = SYSTEM_USER
			self.modified_by = SYSTEM_USER
		elif not self.author_user:
			self.author_user = frappe.session.user

	def after_insert(self) -> None:
		self._update_parent()

	def _update_parent(self) -> None:
		if not self.grievance or not frappe.db.exists("Worker Grievance", self.grievance):
			return

		values = {
			"message_count": frappe.db.count("Worker Grievance Message", {"grievance": self.grievance}),
			"last_message_on": self.sent_on or frappe.utils.now_datetime(),
		}
		if self.direction == DIRECTION_COMPLIANCE:
			first_response = frappe.db.get_value("Worker Grievance", self.grievance, "first_response_on")
			if not first_response:
				values["first_response_on"] = self.sent_on or frappe.utils.now_datetime()

		frappe.db.set_value("Worker Grievance", self.grievance, values)
