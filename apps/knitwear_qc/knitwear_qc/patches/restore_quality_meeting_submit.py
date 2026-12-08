import frappe


def execute():
	"""Restore submit for meeting editors whose site overrides omit the standard right."""
	doctype = "Quality Meeting"
	rows = frappe.get_all(
		"Custom DocPerm", filters={"parent": doctype, "permlevel": 0, "write": 1, "submit": 0},
		fields=["name", "role", "if_owner"],
	)
	for row in rows:
		if row.role in ("System Manager", "Quality Manager") or (row.role == "QC Inspector" and row.if_owner):
			frappe.db.set_value("Custom DocPerm", row.name, "submit", 1)
	if rows:
		frappe.clear_cache(doctype=doctype)
