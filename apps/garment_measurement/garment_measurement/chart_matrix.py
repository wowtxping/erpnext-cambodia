import frappe
from frappe import _

from garment_measurement.masters import order_scope
from garment_measurement.rules import CHART, chart_matrix_name, chart_name, tolerance_limits


def matrix_sizes(chart):
	return frappe.parse_json(chart.size_matrix) or []


def legacy_size(chart):
	return {
		"size_code": chart.size_code,
		"size_run": chart.size_run,
		"unit": chart.measurement_unit,
		"points": [
			{
				"name": row.point_name, "target": row.target_value, "key": int(row.is_key_point),
				"tolerance": tolerance_limits(row.tolerance_minus, row.tolerance_plus),
			}
			for row in chart.points
		],
	}


def size_definition(order, name, size_code=None):
	customer, style = order_scope(order)
	chart = frappe.get_doc(CHART, name)
	if chart.is_matrix and name == chart_matrix_name(customer, style):
		size = next((size for size in matrix_sizes(chart) if size["size_code"] == size_code), None)
		if not size:
			frappe.throw(_("Select a recorded size from the style size chart."))
		return size
	if not chart.is_matrix and name == chart_name(customer, style, chart.size_code):
		# Existing reports and callers can still resolve their historical links.
		return legacy_size(chart)
	frappe.throw(_("The size chart does not belong to this customer and style."))
