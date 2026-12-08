"""Customer PO × colour × size quantities of a production order.

Rows live in Production Size Breakdown.quantities (Production Color Size
Quantity: po_no, color_name, size_code, quantity = customer order quantity,
production_quantity = what the factory actually makes, i.e. customer quantity
plus extra for seconds). One row per non-zero cell. Columns come from the
selected Production Size Run (分码规则). Other modules read the rows with
``order_breakdown_rows(production_order)``.
"""

import json

import frappe
from frappe import _

from garment_measurement.garment_production.doctype.production_size_run.production_size_run import run_sizes
from garment_measurement.masters import production_order
from garment_measurement.rules import (
	BREAKDOWN, breakdown_matrix, lines_to_rows, merge_production, order_quantity, ordered_sizes, parse_breakdown_table,
	size_run_match, split_pasted_text,
)

SIZE_RUN = "Production Size Run"
EDIT_ROLES = ("System Manager", "Measurement Manager")
MAX_IMPORT_CHARS = 500_000


def order_breakdown_rows(order_name):
	"""Return ([(po_no, color, size, customer_qty, production_qty)], column sizes, size run)."""
	if not frappe.db.exists(BREAKDOWN, order_name):
		return [], [], None
	doc = frappe.get_doc(BREAKDOWN, order_name)
	rows = [
		(row.po_no or "", row.color_name, row.size_code, row.quantity or 0,
			row.quantity if row.production_quantity is None else row.production_quantity)
		for row in doc.quantities
	]
	sizes = run_sizes(doc.size_run) if doc.size_run else []
	return rows, ordered_sizes(rows, (doc.size_order or "").split("\n"), sizes), doc.size_run


def can_edit(order):
	if any(role in frappe.get_roles() for role in EDIT_ROLES):
		return True
	return bool(frappe.has_permission("Production Order", "write", doc=order))


def _message(args):
	return _(args[0]).format(*(_(arg) if arg == "grand total" else arg for arg in args[1:]))


def is_manual(order):
	"""Orders without the 手动填写数量 field (older sites) behave as manual."""
	value = order.get("manual_qty")
	return True if value is None else bool(int(value))


def _payload(order, rows, sizes, warnings=()):
	matrix = breakdown_matrix(rows, sizes)
	manual = is_manual(order)
	order_qty, spare = order_quantity(manual, order.qty, matrix["total"], bool(rows))
	warnings = list(warnings)
	if rows and manual and spare < 0:
		warnings.append(_("The typed total quantity {0} is {1} less than the customer breakdown total {2}.").format(
			order_qty, -spare, matrix["total"]))
	return dict(
		matrix, order_quantity=order_qty, manual_qty=manual, spare_qty=spare,
		difference=matrix["total"] - order_qty,
		extra=matrix["production_total"] - matrix["total"], warnings=warnings,
	)


def sync_order_quantity(doc, method=None):
	"""Production Order validate: apply 手动填写数量 to 总数量 and 备用件数."""
	if not doc.meta.has_field("manual_qty"):
		return
	total = None
	if not doc.is_new():
		total = frappe.db.get_value(BREAKDOWN, doc.name, "allocated_quantity")
	has_rows = total is not None and bool(frappe.db.count(
		"Production Color Size Quantity", {"parent": doc.name, "parenttype": BREAKDOWN}))
	doc.qty, spare = order_quantity(is_manual(doc), doc.qty, total, has_rows)
	if doc.meta.has_field("spare_qty"):
		doc.spare_qty = spare


def apply_breakdown_to_order(order_name, total, has_rows):
	"""After the breakdown changes, refresh the order's 总数量 (not manual) and 备用件数."""
	meta = frappe.get_meta("Production Order")
	if not meta.has_field("manual_qty"):
		return None
	values = frappe.db.get_value("Production Order", order_name, ["qty", "manual_qty"], as_dict=True)
	if not values:
		return None
	qty, spare = order_quantity(bool(values.manual_qty), values.qty, total, has_rows)
	update = {"qty": qty}
	if meta.has_field("spare_qty"):
		update["spare_qty"] = spare
	frappe.db.set_value("Production Order", order_name, update)
	return qty


@frappe.whitelist()
def get_breakdown(production_order_name: str):
	order = production_order(production_order_name)
	rows, sizes, size_run = order_breakdown_rows(order.name)
	result = _payload(order, rows, sizes)
	result.update(
		can_edit=can_edit(order), exists=bool(frappe.db.exists(BREAKDOWN, order.name)),
		size_run=size_run, customer=order.get("customer") or "",
		has_manual_field=order.meta.has_field("manual_qty"),
	)
	return result


@frappe.whitelist()
def get_run_sizes(size_run: str):
	if not frappe.db.exists(SIZE_RUN, size_run):
		frappe.throw(_("Size run {0} not found.").format(size_run))
	return run_sizes(size_run)


def _read_file(file_url):
	file_doc = frappe.get_doc("File", {"file_url": file_url})
	file_doc.check_permission("read")
	name = (file_doc.file_name or file_url).lower()
	content = file_doc.get_content()
	if name.endswith(".xlsx"):
		from frappe.utils.xlsxutils import read_xlsx_file_from_attached_file
		return read_xlsx_file_from_attached_file(fcontent=content)
	if name.endswith(".csv") or name.endswith(".txt"):
		if isinstance(content, bytes):
			content = content.decode("utf-8-sig", errors="replace")
		return split_pasted_text(content)
	frappe.throw(_("Upload an .xlsx or .csv file."))


def _editable_order(order_name):
	order = production_order(order_name)
	if not can_edit(order):
		frappe.throw(_("You cannot change this production order's breakdown."), frappe.PermissionError)
	return order


def _active_runs():
	names = frappe.get_all(SIZE_RUN, filters={"is_active": 1}, pluck="name", order_by="modified desc")
	return [(name, run_sizes(name)) for name in names]


@frappe.whitelist(methods=["POST"])
def parse_customer_sheet(production_order_name: str, text: str | None = None, file_url: str | None = None,
		size_run: str | None = None):
	"""Read a pasted/uploaded customer sheet into editor lines; nothing is saved."""
	order = _editable_order(production_order_name)
	if file_url:
		table = _read_file(file_url)
	else:
		if len(text or "") > MAX_IMPORT_CHARS:
			frappe.throw(_("The pasted table is too large."))
		table = split_pasted_text(text or "")
	try:
		parsed = parse_breakdown_table(table)
	except ValueError as error:
		frappe.throw(_message(error.args))
	if not size_run:
		size_run = size_run_match(parsed["sizes"], _active_runs())
	if not size_run:
		frappe.throw(_("No size run contains sizes {0}. Create the size run first.").format(" / ".join(parsed["sizes"])))
	sizes = run_sizes(size_run)
	known = {size.casefold() for size in sizes}
	missing = [size for size in parsed["sizes"] if size.casefold() not in known]
	if missing:
		frappe.throw(_("Sizes {0} are not in size run {1}.").format(" / ".join(missing), size_run))
	canonical = {size.casefold(): size for size in sizes}
	new_rows = [(po, color, canonical[size.casefold()], qty) for po, color, size, qty in parsed["rows"]]
	old_rows, _sizes, _run = order_breakdown_rows(order.name)
	rows = merge_production(old_rows, new_rows)
	result = _payload(order, rows, sizes, [_message(w) for w in parsed["warnings"]])
	result["size_run"] = size_run
	return result


@frappe.whitelist(methods=["POST"])
def save_breakdown(production_order_name: str, size_run: str, lines: str | list):
	order = _editable_order(production_order_name)
	if not size_run or not frappe.db.exists(SIZE_RUN, size_run):
		frappe.throw(_("Select a size run first."))
	if isinstance(lines, str):
		lines = json.loads(lines)
	sizes = run_sizes(size_run)
	try:
		rows = lines_to_rows(lines, sizes)
	except ValueError as error:
		frappe.throw(_message(error.args))
	if frappe.db.exists(BREAKDOWN, order.name):
		doc = frappe.get_doc(BREAKDOWN, order.name, for_update=True)
	else:
		doc = frappe.new_doc(BREAKDOWN)
		doc.production_order = order.name
	doc.size_run = size_run
	doc.set("quantities", [
		{"po_no": po_no, "color_name": color, "size_code": size, "quantity": quantity, "production_quantity": made}
		for po_no, color, size, quantity, made in rows
	])
	doc.size_order = "\n".join(sizes)
	doc.flags.ignore_permissions = True
	doc.save()
	return get_breakdown(order.name)
