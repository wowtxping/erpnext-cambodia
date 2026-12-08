from frappe.model.document import Document

from transit_warehouse import service


class TransitDispatch(Document):
	def validate(self):
		service.validate_dispatch(self)

	def on_trash(self):
		service.guard_dispatch_delete(self)
