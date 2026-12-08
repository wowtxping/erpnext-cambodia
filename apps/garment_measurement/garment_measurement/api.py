from uuid import UUID

import frappe
from frappe import _

from garment_measurement.chart_matrix import matrix_sizes
from garment_measurement.masters import order_scope, production_order, size_codes
from garment_measurement.rules import CHART, REPORT, append_sample, chart_matrix_name, measurement_value, normal_sample_counts

CREATE_ROLES = ("System Manager", "Measurement Manager", "Measurement Operator")


@frappe.whitelist()
def search_orders(style: str):
	frappe.only_for(CREATE_ROLES)
	style = style.strip()
	if not style:
		return []
	limit = 30
	batch_size = 60
	pattern = style.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_")
	pattern = "%" + pattern + "%"
	charts = frappe.get_all(
		CHART, filters={"style_no": ["like", pattern], "is_matrix": 1},
		fields=["name", "customer_scope", "style_no"],
	)
	chart_scopes = {
		((chart.customer_scope or "").casefold(), chart.style_no.casefold()) for chart in charts
		if chart.name == chart_matrix_name(chart.customer_scope, chart.style_no)
	}
	with_chart, without_chart = [], []
	for filters in (
		{"style_no": style},
		[["style_no", "like", pattern], ["style_no", "!=", style]],
	):
		start = 0
		while len(with_chart) < limit and (chart_scopes or len(without_chart) < limit):
			orders = frappe.get_list(
				"Production Order", filters=filters, fields=["name", "style_no", "customer"],
				order_by="modified desc, name asc", start=start, limit_page_length=batch_size,
			)
			if not orders:
				break
			for order in orders:
				customer, order_style = order_scope(order)
				has_chart = (customer.casefold(), order_style.casefold()) in chart_scopes
				candidate = {"name": order.name, "style_no": order.style_no, "has_chart": has_chart}
				if has_chart:
					with_chart.append(candidate)
				elif len(without_chart) < limit:
					without_chart.append(candidate)
			if len(orders) < batch_size:
				break
			start += batch_size
	return (with_chart + without_chart)[:limit]


def charts_for_order(order):
	customer, style = order_scope(order)
	# The report role may read size choices for a production order it can read.
	name = chart_matrix_name(customer, style)
	if not frappe.db.exists(CHART, name):
		return []
	matrix = frappe.get_doc(CHART, name)
	return [
		frappe._dict(
			name=name, size_code=size["size_code"], size_run=size["size_run"],
			has_key_points=any(point["key"] for point in size["points"]),
		)
		for size in matrix_sizes(matrix)
	]


@frappe.whitelist()
def get_order_options(order_name: str):
	frappe.only_for(CREATE_ROLES)
	order = production_order(order_name)
	charts = charts_for_order(order)
	drafts = frappe.get_list(
		REPORT, filters={"production_order": order.name, "owner": frappe.session.user, "docstatus": 0},
		fields=["name", "size_code", "completed_samples", "sample_count", "measurement_batch", "batch_position"],
		order_by="modified desc", limit_page_length=0,
	)
	grouped = {}
	for draft in drafts:
		key = draft.measurement_batch or draft.name
		if key not in grouped or draft.batch_position < grouped[key].batch_position:
			grouped[key] = draft
	return {"charts": charts, "drafts": list(grouped.values())}


def all_size_plan(order):
	charts = charts_for_order(order)
	try:
		counts = normal_sample_counts(len(charts))
	except ValueError as error:
		frappe.throw(_(str(error)))
	runs = {
		run: {size: index for index, size in enumerate(size_codes(run, require_active=False))}
		for run in {chart.size_run for chart in charts}
	}
	charts.sort(key=lambda chart: (
		chart.size_run, runs[chart.size_run].get(chart.size_code, len(runs[chart.size_run])), chart.size_code,
	))
	plan = [
		{"size_chart": chart.name, "size_code": chart.size_code, "sample_count": count}
		for chart, count in zip(charts, counts)
	]
	missing = [
		chart.size_code for chart, count in zip(charts, counts)
		if count > 1 and not chart.has_key_points
	]
	if missing:
		frappe.throw(_("Mark key measurements for sizes {0} before starting.", [", ".join(missing)]))
	return plan


@frappe.whitelist()
def get_all_size_plan(order_name: str):
	frappe.only_for(CREATE_ROLES)
	return all_size_plan(production_order(order_name))


@frappe.whitelist(methods=["POST"])
def start_all_sizes(order_name: str, batch_id: str, expected_plan: list | str):
	frappe.only_for(CREATE_ROLES)
	order = production_order(order_name)
	try:
		batch_id = UUID(batch_id, version=4).hex
	except ValueError:
		frappe.throw(_("Invalid all-size measurement request."))
	# Serialize repeated requests for the same production order.
	frappe.db.get_value("Production Order", order.name, "name", for_update=True)
	existing = frappe.get_list(
		REPORT, filters={"production_order": order.name, "owner": frappe.session.user,
			"measurement_batch": batch_id, "docstatus": ["<", 2]},
		fields=["name", "docstatus"], order_by="batch_position asc", limit_page_length=0,
	)
	if existing:
		pending = next((item for item in existing if item.docstatus == 0), existing[-1])
		return resume_report(pending.name)

	plan = all_size_plan(order)
	if plan != frappe.parse_json(expected_plan):
		frappe.throw(_("Size charts changed. Reopen the all-size plan to continue."))
	report = frappe.get_doc({
		"doctype": REPORT,
		"production_order": order.name,
		"size_chart": plan[0]["size_chart"],
		"sample_count": sum(item["sample_count"] for item in plan),
		"key_points_only": 0,
		"measurement_batch": batch_id,
	})
	report.flags.aligned_plan = plan
	report.insert()
	return report_state(report)


def batch_state(report):
	if not report.measurement_batch:
		return None
	reports = frappe.get_list(
		REPORT, filters={"production_order": report.production_order, "owner": report.owner,
			"measurement_batch": report.measurement_batch, "docstatus": ["<", 2]},
		fields=["name", "size_code", "sample_count", "completed_samples", "docstatus"],
		order_by="batch_position asc", limit_page_length=0,
	)
	next_report = next((item for item in reports if item.docstatus == 0), None)
	return {
		"position": report.batch_position,
		"size_count": len(reports),
		"completed": sum(item.completed_samples for item in reports),
		"total": sum(item.sample_count for item in reports),
		"next_report": next_report.name if next_report else None,
		"next_size": next_report.size_code if next_report else None,
	}


@frappe.whitelist()
def get_size_options(size_run: str):
	frappe.only_for(("System Manager", "Measurement Manager"))
	return size_codes(size_run)


def report_state(report):
	sample_number = report.completed_samples + 1
	sizes = report.aligned_sizes()
	aligned_sample = report.aligned_sample(min(sample_number, report.sample_count), sizes)
	points = report.points_for_inspection(sample_number)
	size_code, unit = report.size_code, report.measurement_unit
	size_sample_number, size_sample_count = sample_number, report.sample_count
	key_only = bool(
		report.measurement_batch and report.sample_count > 1 and sample_number == 2
		and points and all(point.get("key") for point in points)
	)
	if aligned_sample:
		size, position, size_sample_number = aligned_sample
		size_code, unit = size["size_code"], size["unit"]
		size_sample_count = size["sample_count"]
		key_only = size_sample_number == 2 and sample_number <= report.sample_count
		batch = {"position": position, "size_count": len(sizes),
			"completed": report.completed_samples, "total": report.sample_count}
	else:
		batch = batch_state(report)
	last_sample = [row for row in report.readings if row.sample_number == report.completed_samples]
	draft = sample_draft(report)
	return {
		"name": report.name,
		"production_order": report.production_order,
		"style_no": report.style_no,
		"size_code": size_code,
		"unit": unit,
		"size_sample_number": size_sample_number,
		"size_sample_count": size_sample_count,
		"sample_count": report.sample_count,
		"completed_samples": report.completed_samples,
		"points": points,
		"second_sample_key_only": key_only,
		"draft_values": draft.get("values", []),
		"draft_revision": draft.get("revision", 0),
		"batch": batch,
		"has_tolerance": bool(report.has_tolerance),
		"defective_samples": report.defective_samples,
		"major_defects": report.major_defects,
		"defect_rate": report.defect_rate if report.has_tolerance and report.completed_samples else None,
		"last_sample_defects": [
			{"point_name": row.point_name, "deviation": row.signed_deviation, "excess": row.tolerance_excess,
				"unit": row.unit or report.measurement_unit}
			for row in last_sample if row.signed_deviation
		],
		"submitted": report.docstatus.is_submitted(),
	}


@frappe.whitelist(methods=["POST"])
def start_report(
	order_name: str, size_chart: str, sample_count: int, key_points_only: bool = True, size_code: str | None = None,
):
	frappe.only_for(CREATE_ROLES)
	report = frappe.get_doc({
		"doctype": REPORT,
		"production_order": order_name,
		"size_chart": size_chart,
		"sample_count": sample_count,
		"key_points_only": int(key_points_only),
	})
	report.flags.requested_size = size_code
	report.insert()
	return report_state(report)


def load_report(name, *, lock=False):
	frappe.only_for(CREATE_ROLES)
	report = frappe.get_doc(REPORT, name, for_update=lock, check_permission="read")
	production_order(report.production_order)
	return report


@frappe.whitelist()
def resume_report(name: str):
	return report_state(load_report(name))


def sample_draft(report):
	return frappe.parse_json(report.sample_draft) if report.sample_draft else {}


def check_draft_revision(draft, revision):
	if draft.get("revision", 0) != revision:
		frappe.throw(_("The sample draft changed in another window. Reopen the report to continue."))


@frappe.whitelist(methods=["POST"])
def save_sample_draft(name: str, sample_number: int, values: list | str, revision: int):
	report = load_report(name, lock=True)
	report.check_permission("write")
	if (not report.docstatus.is_draft() or sample_number != report.completed_samples + 1
		or sample_number > report.sample_count):
		frappe.throw(_("This sample is no longer open. Reopen the report to continue."))
	values = frappe.parse_json(values)
	if not isinstance(values, list) or len(values) != len(report.points_for_inspection(sample_number)):
		frappe.throw(_("The draft must match the measurement points."))
	try:
		values = [None if value is None else measurement_value(value) for value in values]
	except ValueError as error:
		frappe.throw(_(str(error)))
	draft = sample_draft(report)
	if draft.get("values") == values:
		return draft["revision"]
	check_draft_revision(draft, revision)
	revision += 1
	report.db_set("sample_draft", frappe.as_json({"revision": revision, "values": values}))
	return revision


@frappe.whitelist(methods=["POST"])
def save_sample(name: str, sample_number: int, values: list | str, draft_revision: int | None = None):
	report = load_report(name, lock=True)
	report.check_permission("write")
	if not report.docstatus.is_draft():
		frappe.throw(_("This measurement report has already been submitted."))
	try:
		rows = append_sample(
			report.points_for_inspection(sample_number), report.sample_count, report.reading_values(),
			sample_number, frappe.parse_json(values), **report.reading_scope(sample_number),
		)
	except ValueError as error:
		frappe.throw(_(str(error)))
	if rows:
		if draft_revision is not None:
			check_draft_revision(sample_draft(report), draft_revision)
		report.sample_draft = None
		report.extend("readings", rows)
		report.save()
	return report_state(report)


@frappe.whitelist(methods=["POST"])
def submit_report(name: str):
	report = load_report(name, lock=True)
	report.check_permission("submit")
	if report.docstatus.is_draft():
		report.submit()
	return report_state(report)
