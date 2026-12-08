from frappe.model.document import Document

from transit_warehouse import shipment


class TransitShipment(Document):
	def validate(self):
		shipment.validate_shipment(self)

	def before_submit(self):
		shipment.before_submit(self)

	def on_submit(self):
		shipment.on_submit(self)

	def before_cancel(self):
		shipment.before_cancel(self)

	def on_cancel(self):
		shipment.on_cancel(self)
