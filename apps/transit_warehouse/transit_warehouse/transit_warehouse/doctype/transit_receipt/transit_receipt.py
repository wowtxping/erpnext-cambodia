from frappe.model.document import Document

from transit_warehouse import service


class TransitReceipt(Document):
	def validate(self):
		service.validate_receipt(self)

	def on_update(self):
		service.refresh_dispatch(self.dispatch)

	def on_trash(self):
		service.refresh_dispatch(self.dispatch, exclude_receipt=self.name)
