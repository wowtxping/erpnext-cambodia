import frappe
from frappe import _
from frappe.model.document import Document

from garment_measurement.rules import size_label


class ProductionSizeRun(Document):
	def validate(self):
		self.run_name = (self.run_name or "").strip()
		seen = set()
		for row in self.sizes:
			row.size = size_label(row.size)
			key = row.size.casefold()
			if not key:
				frappe.throw(_("Enter a size on every row."))
			if key in seen:
				frappe.throw(_("Size {0} appears twice.").format(row.size))
			seen.add(key)
		if not seen:
			frappe.throw(_("Add at least one size."))
		self.size_summary = " / ".join(row.size for row in self.sizes)[:140]


def run_sizes(name):
	"""Sizes of a production size run in column order (no permission check: shown on orders)."""
	return [row.size for row in frappe.get_all(
		"Production Size Run Item", filters={"parent": name, "parenttype": "Production Size Run"},
		fields=["size"], order_by="idx asc",
	)]
