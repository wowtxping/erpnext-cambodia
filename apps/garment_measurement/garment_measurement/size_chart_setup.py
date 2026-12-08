import frappe
from frappe import _
from frappe.utils import cint

from garment_measurement.chart_matrix import matrix_sizes
from garment_measurement.masters import order_scope, production_order, size_codes
from garment_measurement.rules import CHART, chart_matrix_name, measurement_value, tolerance_limits

MANAGER_ROLES = ("System Manager", "Measurement Manager")


def point_names(points):
	return [{"name": point["name"], "key": point["key"]} for point in points]


def shared_points(sizes):
	points = {}
	for size in sizes:
		for point in point_names(size["points"]):
			points.setdefault(point["name"].casefold(), point)
	return list(points.values())


def edit_points(sizes, size):
	stored = {point["name"].casefold(): point for point in size["points"]}
	return [
		{**point, "key": stored.get(point["name"].casefold(), point)["key"]}
		for point in shared_points(sizes)
	]


@frappe.whitelist()
def get_setup(order_name: str, template_name: str | None = None, edit_size: str | None = None):
	frappe.only_for(MANAGER_ROLES)
	customer, style = order_scope(production_order(order_name))
	name = chart_matrix_name(customer, style)
	if template_name and template_name != name:
		frappe.throw(_("The template size chart does not belong to this customer and style."))
	result = {"style": style, "existing_sizes": []}
	if not frappe.db.exists(CHART, name):
		return result

	matrix = frappe.get_doc(CHART, name, check_permission="read")
	sizes = matrix_sizes(matrix)
	points = shared_points(sizes)
	result.update(
		size_run=matrix.size_run, unit=matrix.measurement_unit, points=points,
		existing_sizes=[size["size_code"] for size in sizes],
	)
	if edit_size:
		size = next((size for size in sizes if size["size_code"] == edit_size), None)
		if not size:
			frappe.throw(_("Select a recorded size from the style size chart."))
		stored = {point["name"].casefold(): point for point in size["points"]}
		points = edit_points(sizes, size)
		result.update(
			size_run=size["size_run"], unit=size["unit"], points=points,
			sizes=[edit_size], edited_size=size,
			edit_values=[stored.get(point["name"].casefold(), {}) for point in points],
		)
	elif template_name:
		names = {point["name"].casefold() for point in points}
		result["sizes"] = size_codes(matrix.size_run)
		result["completed_sizes"] = [
			size["size_code"] for size in sizes
			if {point["name"].casefold() for point in size["points"] if point["target"] is not None} == names
		]
	return result


@frappe.whitelist(methods=["POST"])
def add_size_charts(
	order_name: str, size_run: str, unit: str, points: list | str, sizes: list | str,
	template_name: str | None = None, original_size: dict | str | None = None,
):
	frappe.only_for(MANAGER_ROLES)
	order = production_order(order_name)
	customer, style = order_scope(order)
	name = chart_matrix_name(customer, style)
	if template_name and template_name != name:
		frappe.throw(_("The template size chart does not belong to this customer and style."))
	frappe.get_doc("Accessory Size Run", size_run, check_permission="read")
	allowed = set(size_codes(size_run, require_active=not original_size))
	points, sizes = frappe.parse_json(points), frappe.parse_json(sizes)
	original_size = frappe.parse_json(original_size) if original_size else None
	if not isinstance(points, list) or not points or not isinstance(sizes, list) or not sizes:
		frappe.throw(_("Add at least one measurement point and one size."))
	names = [(point.get("name") or "").strip() for point in points]
	if not all(names) or len({label.casefold() for label in names}) != len(names):
		frappe.throw(_("Enter a different name for each measurement point."))
	codes = [size.get("code") for size in sizes]
	if len(set(codes)) != len(codes) or not set(codes) <= allowed or unit not in ("cm", "mm", "in"):
		frappe.throw(_("Select a different size from the run for each size chart."))

	matrix = frappe.get_doc(CHART, name, for_update=True, check_permission="write") if frappe.db.exists(CHART, name) else None
	current = matrix_sizes(matrix) if matrix else []
	by_code = {size["size_code"].casefold(): size for size in current}
	if original_size:
		code = original_size.get("size_code")
		if (not matrix or not code or codes != [code] or original_size != by_code.get(code.casefold())
			or points != edit_points(current, original_size) or unit != original_size["unit"]
			or size_run != original_size["size_run"]):
			frappe.throw(_("The template size chart changed. Reopen it before adding another size."))
	elif matrix and (points != shared_points(current) or (template_name and size_run != matrix.size_run)):
		frappe.throw(_("The template size chart changed. Reopen it before adding another size."))

	for size in sizes:
		code = size["code"]
		values = size.get("values")
		if not isinstance(values, list) or len(values) != len(points):
			frappe.throw(_("Enter every measurement for size {0}.", [code]))
		readings = []
		for point, label, value in zip(points, names, values):
			try:
				target = measurement_value(value.get("target"))
				limits = tolerance_limits(value.get("minus"), value.get("plus"))
			except ValueError as error:
				frappe.throw(_("Size {0}, {1}: {2}", [code, label, _(str(error))]))
			readings.append({"name": label, "key": cint(point.get("key")), "target": target, "tolerance": list(limits) if limits else None})
		new_size = {"size_code": code, "size_run": size_run, "unit": unit, "points": readings}
		old_size = by_code.get(code.casefold())
		if old_size and not original_size and new_size != old_size:
			frappe.throw(_("A size chart already exists for size {0}.", [code]))
		by_code[code.casefold()] = new_size

	if not matrix:
		matrix = frappe.get_doc({
			"doctype": CHART, "is_matrix": 1, "reference_order": order.name,
			"size_run": size_run, "measurement_unit": unit,
		})
	matrix.size_matrix = frappe.as_json(list(by_code.values()))
	matrix.flags.matrix_write = True
	matrix.flags.matrix_scope = (customer, style)
	matrix.save()
	return {"name": matrix.name, "size_count": len(codes)}


@frappe.whitelist()
def get_matrix(name: str):
	matrix = frappe.get_doc(CHART, name, check_permission="read")
	if not matrix.is_matrix:
		return {"matrix": chart_matrix_name(matrix.customer_scope, matrix.style_no)}
	sizes = matrix_sizes(matrix)
	runs = {
		run: {code: index for index, code in enumerate(size_codes(run, require_active=False))}
		for run in {size["size_run"] for size in sizes}
	}
	return {
		"points": shared_points(sizes),
		"sizes": sorted(sizes, key=lambda size: (
			size["size_run"] != matrix.size_run, size["size_run"],
			runs[size["size_run"]].get(size["size_code"], len(runs[size["size_run"]])), size["size_code"],
		)),
	}
