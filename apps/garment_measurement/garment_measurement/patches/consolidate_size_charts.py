import frappe

from garment_measurement.chart_matrix import legacy_size, matrix_sizes
from garment_measurement.rules import CHART, chart_matrix_name


def execute():
	groups = {}
	for row in frappe.get_all(
		CHART, filters={"is_matrix": 0},
		fields=["name", "customer_scope", "style_no", "size_code", "reference_order"],
		order_by="creation asc, name asc",
	):
		groups.setdefault(chart_matrix_name(row.customer_scope, row.style_no), []).append(row)

	for name, rows in groups.items():
		first = rows[0]
		matrix = frappe.get_doc(CHART, name) if frappe.db.exists(CHART, name) else None
		sizes = list(matrix_sizes(matrix)) if matrix else []
		seen = {size["size_code"].casefold() for size in sizes}
		for row in rows:
			if not row.size_code or row.size_code.casefold() in seen:
				continue
			sizes.append(legacy_size(frappe.get_doc(CHART, row.name)))
			seen.add(row.size_code.casefold())
		if not sizes or (matrix and sizes == matrix_sizes(matrix)):
			continue
		if not matrix:
			matrix = frappe.get_doc({
				"doctype": CHART, "is_matrix": 1, "reference_order": first.reference_order,
				"size_run": sizes[0]["size_run"], "measurement_unit": sizes[0]["unit"],
			})
		matrix.size_matrix = frappe.as_json(sizes)
		matrix.flags.matrix_write = True
		matrix.flags.matrix_scope = (first.customer_scope or "", first.style_no)
		matrix.save(ignore_permissions=True)
