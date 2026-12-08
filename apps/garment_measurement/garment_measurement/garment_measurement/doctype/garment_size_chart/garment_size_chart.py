import frappe
from frappe import _
from frappe.model.document import Document

from garment_measurement.chart_matrix import matrix_sizes

from garment_measurement.masters import checked_value, order_scope, production_order, size_codes
from garment_measurement.rules import CHART, chart_matrix_name, chart_name, tolerance_limits


class GarmentSizeChart(Document):
	def autoname(self):
		customer, style = self.flags.matrix_scope or order_scope(production_order(self.reference_order))
		self.name = chart_matrix_name(customer, style) if self.is_matrix else chart_name(customer, style, self.size_code)

	def validate(self):
		self.customer_scope, self.style_no = self.flags.matrix_scope or order_scope(production_order(self.reference_order))
		if self.is_matrix:
			if not self.flags.matrix_write or not matrix_sizes(self):
				frappe.throw(_("Use the size chart editor to edit the matrix."))
			if self.name != chart_matrix_name(self.customer_scope, self.style_no):
				frappe.throw(_("The size chart does not belong to this customer and style."))
			return
		if self.is_new() or frappe.db.exists(CHART, chart_matrix_name(self.customer_scope, self.style_no)):
			frappe.throw(_("Use the style size chart to add or edit sizes."))
		if not self.size_code or not self.points:
			frappe.throw(_("Add at least one measurement point and one size."))
		sizes = {size.casefold(): size for size in size_codes(self.size_run)}
		self.size_code = sizes.get((self.size_code or "").strip().casefold())
		if not self.size_code:
			frappe.throw(_("Select a size from the accessory size run."))
		if self.name != chart_name(self.customer_scope, self.style_no, self.size_code):
			frappe.throw(_("Create a new size chart when the customer, style, or size changes."))

		names = set()
		for row in self.points:
			row.point_name = (row.point_name or "").strip()
			key = row.point_name.casefold()
			if not key or key in names:
				frappe.throw(_("Enter a different name for each measurement point."))
			names.add(key)
			row.target_value = checked_value(row.target_value)
			try:
				limits = tolerance_limits(row.tolerance_minus, row.tolerance_plus)
			except ValueError as error:
				frappe.throw(_(str(error)))
			row.tolerance_minus, row.tolerance_plus = (
				"" if limits is None else format(limits[index], ".4f").rstrip("0").rstrip(".")
				for index in range(2)
			)
