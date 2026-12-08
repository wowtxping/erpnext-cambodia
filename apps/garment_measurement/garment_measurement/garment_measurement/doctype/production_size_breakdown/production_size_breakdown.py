import frappe
from frappe import _
from frappe.model.document import Document

from garment_measurement.garment_production.doctype.production_size_run.production_size_run import run_sizes
from garment_measurement.masters import order_scope, production_order
from garment_measurement.rules import breakdown_total, ordered_sizes


class ProductionSizeBreakdown(Document):
	def validate(self):
		order = production_order(self.production_order)
		_customer, self.style_no = order_scope(order)
		self.order_quantity = order.qty or 0
		sizes = run_sizes(self.size_run) if self.size_run else []
		canonical_sizes = {size.casefold(): size for size in sizes}
		for row in self.quantities:
			row.po_no = (row.po_no or "").strip()
			row.color_name = (row.color_name or "").strip()
			size = (row.size_code or "").strip()
			row.size_code = canonical_sizes.get(size.casefold(), size)
			row.quantity = row.quantity or 0
			if row.production_quantity is None or row.production_quantity == "":
				row.production_quantity = row.quantity
		rows = [
			(row.po_no, row.color_name, row.size_code, row.quantity, row.production_quantity)
			for row in self.quantities
		]
		try:
			self.allocated_quantity, self.production_total = breakdown_total(rows, sizes, self.order_quantity)
		except ValueError as error:
			frappe.throw(_(error.args[0]).format(*error.args[1:]))
		self.unallocated_quantity = self.order_quantity - self.allocated_quantity
		self.size_order = "\n".join(ordered_sizes(rows, (self.size_order or "").split("\n"), sizes))

	def on_update(self):
		from garment_measurement.breakdown import apply_breakdown_to_order

		qty = apply_breakdown_to_order(self.production_order, self.allocated_quantity, bool(self.quantities))
		if qty is not None:
			if qty != self.order_quantity:
				self.db_set({"order_quantity": qty, "unallocated_quantity": qty - self.allocated_quantity})
			return
		if self.quantities and self.allocated_quantity != self.order_quantity:
			frappe.msgprint(
				_("Breakdown total {0} does not match the production order quantity {1}.").format(
					self.allocated_quantity, self.order_quantity),
				indicator="orange", alert=True,
			)
