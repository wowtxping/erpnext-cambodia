from frappe.model.document import Document

from transit_warehouse import factory


class TransitFactory(Document):
	def validate(self):
		factory.validate_factory(self)

	def on_update(self):
		factory.on_factory_update(self)
