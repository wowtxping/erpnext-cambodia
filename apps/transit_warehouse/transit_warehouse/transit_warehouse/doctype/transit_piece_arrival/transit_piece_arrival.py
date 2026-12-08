from frappe.model.document import Document

from transit_warehouse import service


class TransitPieceArrival(Document):
	def validate(self):
		service.validate_piece_arrival(self)

	def before_submit(self):
		service.sign_piece_arrival(self)
