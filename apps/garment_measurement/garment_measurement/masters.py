import frappe
from frappe import _

from garment_measurement.rules import SIZE_RUN, measurement_value


def production_order(name):
	return frappe.get_doc("Production Order", name, check_permission="read")


def order_scope(order):
	style = (order.style_no or "").strip()
	if not style:
		frappe.throw(_("The production order needs a style number."))
	return (order.customer or "").strip(), style


def size_codes(size_run, *, require_active=True):
	rule = frappe.get_doc(SIZE_RUN, size_run, check_permission="read")
	if require_active and not rule.is_active:
		frappe.throw(_("Select an active accessory size run."))
	rows = sorted(rule.sizes, key=lambda row: (row.sort_order, row.idx))
	return list(dict.fromkeys(row.size.strip() for row in rows if row.size and row.size.strip()))


def checked_value(value):
	try:
		return measurement_value(value)
	except ValueError as error:
		frappe.throw(_(str(error)))
