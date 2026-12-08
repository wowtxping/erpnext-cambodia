"""Dashboard, editable fiber standards, and shelf map APIs for Yarn Management."""

from __future__ import annotations

import json

import frappe
from frappe import _

from yarn_management.domain.constants import (
	DEFECTIVE_YARN_LOCATION,
	ISSUE_DRAFT,
	ISSUE_WAIT_SIGN,
	LIFE_IN_STOCK,
	LIFE_ISSUED_OUT,
	LIFE_PARTIAL_ISSUED,
	LIFE_WAIT_PUTAWAY,
	QC_DRAFT,
	QC_PENDING,
	QC_WAIT_QA,
	RETURN_DRAFT,
	RETURN_WAIT_SIGN,
	TOPUP_OPEN_STATUSES,
	SHADE_PENDING,
)
from yarn_management.domain.standards import compute_blend_standards, regain_to_moisture_content
from yarn_management.domain.workflow import (
	can_yarn_qa,
	can_yarn_qc,
	can_yarn_supervise,
	is_po_yarn_complete,
)
from yarn_management.yarn_management.utils import get_active_fiber_standards_map


@frappe.whitelist()
def get_fiber_standards() -> list[dict]:
	if frappe.db.exists("DocType", "Yarn Fiber Standard"):
		rows = frappe.get_all(
			"Yarn Fiber Standard",
			fields=[
				"name",
				"fiber_name",
				"fiber_name_en",
				"fiber_code",
				"official_regain_pct",
				"standard_moisture_pct",
				"regain_tolerance_pct",
				"shrinkage_len_min",
				"shrinkage_len_max",
				"shrinkage_wid_min",
				"shrinkage_wid_max",
				"count_tolerance_pct",
				"standard_source",
				"sort_order",
				"is_active",
			],
			order_by="sort_order asc, fiber_name asc",
			limit_page_length=200,
		)
		if rows:
			return rows
	rows = list(get_active_fiber_standards_map().values())
	for r in rows:
		r["standard_moisture_pct"] = regain_to_moisture_content(float(r.get("official_regain_pct") or 0.0))
	return rows


@frappe.whitelist()
def preview_blend_standards(blend_items) -> dict:
	if isinstance(blend_items, str):
		blend_items = json.loads(blend_items or "[]")
	try:
		return compute_blend_standards(blend_items, get_active_fiber_standards_map())
	except ValueError as exc:
		frappe.throw(str(exc))
		return {}


@frappe.whitelist()
def save_fiber_standard(
	fiber_name: str,
	official_regain_pct,
	regain_tolerance_pct=1.5,
	shrinkage_len_min=-5.0,
	shrinkage_len_max=3.0,
	shrinkage_wid_min=-5.0,
	shrinkage_wid_max=3.0,
	count_tolerance_pct=3.5,
	fiber_name_en: str = "",
	fiber_code: str = "",
	standard_source: str = "",
) -> dict:
	roles = frappe.get_roles()
	if not (can_yarn_supervise(roles) or can_yarn_qc(roles) or can_yarn_qa(roles)):
		frappe.throw(_("仅纱线仓库主管、QC 或 QA 可编辑成分标准"), frappe.PermissionError)

	fname = (fiber_name or "").strip()
	if not fname:
		frappe.throw(_("请填写纤维成分名称"))

	regain = round(float(official_regain_pct or 0.0), 2)
	if regain < 0 or regain > 50:
		frappe.throw(_("公定回潮率应在 0% ~ 50% 之间"))

	payload = {
		"fiber_name": fname,
		"official_regain_pct": regain,
		"regain_tolerance_pct": round(1.5 if regain_tolerance_pct in (None, "") else float(regain_tolerance_pct), 2),
		"shrinkage_len_min": round(-5.0 if shrinkage_len_min in (None, "") else float(shrinkage_len_min), 2),
		"shrinkage_len_max": round(3.0 if shrinkage_len_max in (None, "") else float(shrinkage_len_max), 2),
		"shrinkage_wid_min": round(-5.0 if shrinkage_wid_min in (None, "") else float(shrinkage_wid_min), 2),
		"shrinkage_wid_max": round(3.0 if shrinkage_wid_max in (None, "") else float(shrinkage_wid_max), 2),
		"count_tolerance_pct": round(3.5 if count_tolerance_pct in (None, "") else float(count_tolerance_pct), 2),
		"is_active": 1,
	}
	if fiber_name_en:
		payload["fiber_name_en"] = fiber_name_en.strip()
	if fiber_code:
		payload["fiber_code"] = fiber_code.strip()
	if standard_source:
		payload["standard_source"] = standard_source.strip()

	if frappe.db.exists("Yarn Fiber Standard", fname):
		doc = frappe.get_doc("Yarn Fiber Standard", fname)
		doc.check_permission("write")
		doc.update(payload)
		doc.save()
	else:
		doc = frappe.get_doc({"doctype": "Yarn Fiber Standard", **payload})
		doc.insert()
	return doc.as_dict()


def _get_readable_list(doctype: str, **kwargs) -> list:
	# get_list applies row permissions. An optional dashboard source can be unavailable.
	if not frappe.has_permission(doctype, "read"):
		return []
	return frappe.get_list(doctype, **kwargs)


def _count_readable(doctype: str, filters: dict) -> int:
	rows = _get_readable_list(
		doctype, filters=filters, fields=[{"COUNT": "name", "as": "count"}], order_by=None
	)
	return int(rows[0].get("count") or 0) if rows else 0


@frappe.whitelist()
def get_home_summary() -> dict:
	in_stock_count = _count_readable(
		"Yarn Record",
		filters={"is_closed": 0, "lifecycle_status": ["in", [LIFE_IN_STOCK, LIFE_PARTIAL_ISSUED]]},
	)
	pending_qc_count = _count_readable(
		"Yarn Record",
		filters={"is_closed": 0, "received_weight_kg": [">", 0], "qc_status": ["in", [QC_PENDING, QC_DRAFT, QC_WAIT_QA]]},
	)
	pending_shade_count = _count_readable(
		"Yarn Record",
		filters={"is_closed": 0, "requires_shade_card": 1, "shade_card_status": ["in", [SHADE_PENDING, "草稿", "已退回"]]},
	)
	pending_issue_count = _count_readable(
		"Yarn Issue",
		filters={"issue_status": ["in", [ISSUE_DRAFT, ISSUE_WAIT_SIGN]]},
	)
	pending_return_count = _count_readable(
		"Yarn Return",
		filters={"return_status": ["in", [RETURN_DRAFT, RETURN_WAIT_SIGN]]},
	)
	pending_topup_count = (
		_count_readable("Yarn Top-up Request", filters={"topup_status": ["in", list(TOPUP_OPEN_STATUSES)]})
		if frappe.db.exists("DocType", "Yarn Top-up Request")
		else 0
	)
	return {
		"pending_topup_count": int(pending_topup_count or 0),
		"in_stock_count": int(in_stock_count or 0),
		"pending_qc_count": int(pending_qc_count or 0),
		"pending_shade_count": int(pending_shade_count or 0),
		"pending_issue_count": int(pending_issue_count or 0),
		"pending_return_count": int(pending_return_count or 0),
	}


_YARN_DASHBOARD_FIELDS = [
	"name",
	"production_order",
	"style_no",
	"customer",
	"composition_summary",
	"yarn_count",
	"color_name",
	"dye_lot",
	"receipt_date",
	"doc_bags",
	"doc_weight_kg",
	"received_bags",
	"received_weight_kg",
	"issued_bags",
	"issued_weight_kg",
	"returned_bags",
	"returned_weight_kg",
	"current_stock_bags",
	"current_stock_weight_kg",
	"qc_status",
	"requires_shade_card",
	"shade_card_status",
	"is_stocked",
	"shelf_location",
	"lifecycle_status",
	"manual_yarn_complete",
	"is_closed",
]


def _build_dashboard_record_filters(
	customer: str,
	style_no: str,
	composition: str,
	state_filter: str,
) -> tuple[dict, list[list[str]] | None]:
	sf = (state_filter or "in_production").strip()
	filters: dict = {}
	if sf == "in_production":
		filters["is_closed"] = 0
	elif sf == "pending_qc":
		filters["is_closed"] = 0
		filters["qc_status"] = ["in", [QC_PENDING, QC_DRAFT, QC_WAIT_QA]]
	elif sf == "pending_putaway":
		filters["is_closed"] = 0
		filters["lifecycle_status"] = LIFE_WAIT_PUTAWAY
	elif sf == "in_stock":
		filters["is_closed"] = 0
		filters["lifecycle_status"] = ["in", [LIFE_IN_STOCK, LIFE_PARTIAL_ISSUED]]
	elif sf == "issued":
		filters["is_closed"] = 0
		filters["lifecycle_status"] = ["in", [LIFE_PARTIAL_ISSUED, LIFE_ISSUED_OUT]]
	elif sf == "closed":
		filters["is_closed"] = 1
	elif sf != "all":
		filters["is_closed"] = 0

	cust_q = (customer or "").strip()
	comp_q = (composition or "").strip()
	style_q = (style_no or "").strip()
	if cust_q:
		filters["customer"] = ["like", f"%{cust_q}%"]
	if comp_q:
		filters["composition_summary"] = ["like", f"%{comp_q}%"]
	or_filters = (
		[["style_no", "like", f"%{style_q}%"], ["production_order", "like", f"%{style_q}%"]]
		if style_q
		else None
	)
	return filters, or_filters


@frappe.whitelist()
def get_yarn_dashboard_data(
	customer: str = "",
	style_no: str = "",
	composition: str = "",
	state_filter: str = "in_production",
) -> dict:
	frappe.has_permission("Yarn Record", "read", throw=True)
	active_pos = _get_readable_list(
		"Production Order",
		filters={"is_completed": 0},
		fields=["name", "style_no", "customer", "process", "qty", "delivery_date"],
		limit_page_length=2000,
	)
	active_po_map = {p["name"]: p for p in active_pos}

	active_records = frappe.get_list(
		"Yarn Record",
		filters={"is_closed": 0},
		fields=_YARN_DASHBOARD_FIELDS,
		order_by="receipt_date desc, modified desc",
		limit_page_length=0,
	)

	active_by_po: dict[str, list[dict]] = {}
	for rec in active_records:
		active_by_po.setdefault(rec.get("production_order") or "", []).append(rec)

	yarn_complete_pos: list[str] = []
	pending_qc_pos: list[str] = []
	for po_name, recs in active_by_po.items():
		if not po_name:  # 多款共用 records have no single PO
			continue
		manual = any(int(r.get("manual_yarn_complete") or 0) for r in recs)
		if is_po_yarn_complete(recs, manual_complete=manual):
			yarn_complete_pos.append(po_name)
		if any(float(r.get("received_weight_kg") or 0.0) > 0 and r.get("qc_status") in (QC_PENDING, QC_DRAFT, QC_WAIT_QA) for r in recs):
			pending_qc_pos.append(po_name)

	# Build per-uncompleted-style yarn & shelf breakdown
	uncompleted_style_yarns: list[dict] = []
	uncompleted_total_weight = 0.0
	uncompleted_total_bags = 0
	for po_name, po in active_po_map.items():
		recs = active_by_po.get(po_name, [])
		stock_recs = [r for r in recs if float(r.get("current_stock_weight_kg") or 0.0) > 0]
		s_weight = round(sum(float(r.get("current_stock_weight_kg") or 0.0) for r in stock_recs), 2)
		s_bags = sum(int(r.get("current_stock_bags") or 0) for r in stock_recs)
		shelves = sorted({r.get("shelf_location") or "未上架" for r in stock_recs}) if stock_recs else []
		uncompleted_total_weight = round(uncompleted_total_weight + s_weight, 2)
		uncompleted_total_bags += s_bags
		uncompleted_style_yarns.append(
			{
				"production_order": po_name,
				"style_no": po.get("style_no") or "",
				"customer": po.get("customer") or "",
				"record_count": len(recs),
				"stock_bags": s_bags,
				"stock_weight_kg": s_weight,
				"shelves": "、".join(shelves) if shelves else "暂无在库纱线",
			}
		)

	pending_issue_count = _count_readable(
		"Yarn Issue",
		filters={"issue_status": ["in", [ISSUE_DRAFT, ISSUE_WAIT_SIGN]]},
	)
	pending_return_count = _count_readable(
		"Yarn Return",
		filters={"return_status": ["in", [RETURN_DRAFT, RETURN_WAIT_SIGN]]},
	)

	rec_filters, rec_or_filters = _build_dashboard_record_filters(
		customer, style_no, composition, state_filter
	)
	if rec_filters == {"is_closed": 0} and not rec_or_filters:
		filtered_records = active_records
	else:
		filtered_records = frappe.get_list(
			"Yarn Record",
			filters=rec_filters,
			or_filters=rec_or_filters,
			fields=_YARN_DASHBOARD_FIELDS,
			order_by="receipt_date desc, modified desc",
			limit_page_length=0,
		)

	by_shelf: dict[str, list[dict]] = {}
	for rec in filtered_records:
		loc = rec.get("shelf_location") or ""
		if loc and int(rec.get("is_stocked") or 0):
			by_shelf.setdefault(loc, []).append(rec)

	locations = _get_readable_list(
		"Yarn Shelf Location",
		filters={"is_active": 1, "location_code": ["!=", DEFECTIVE_YARN_LOCATION]},
		fields=["name", "location_code", "zone", "rack", "shelf_level", "row_index", "col_index", "display_label"],
		order_by="zone asc, row_index asc, col_index asc, location_code asc",
		limit_page_length=500,
	)
	for loc in locations:
		loc["items"] = by_shelf.get(loc["location_code"], [])

	option_source = active_records if rec_filters.get("is_closed") == 0 else filtered_records
	customers = sorted({r["customer"] for r in option_source if r.get("customer")})
	compositions = sorted({r["composition_summary"] for r in option_source if r.get("composition_summary")})

	return {
		"kpis": {
			"uncompleted_styles_count": len(active_po_map),
			"uncompleted_yarn_weight_kg": uncompleted_total_weight,
			"uncompleted_yarn_bags": uncompleted_total_bags,
			"yarn_complete_styles_count": len(yarn_complete_pos),
			"pending_qc_styles_count": len(pending_qc_pos),
			"pending_issue_count": int(pending_issue_count or 0),
			"pending_return_count": int(pending_return_count or 0),
		},
		"uncompleted_style_yarns": uncompleted_style_yarns[:200],
		"shelf_locations": locations,
		"records": filtered_records,
		"filters": {
			"customers": customers,
			"compositions": compositions,
		},
	}


@frappe.whitelist()
def get_shelf_map_for_picker() -> list[dict]:
	frappe.has_permission("Yarn Shelf Location", "read", throw=True)
	locations = frappe.get_list(
		"Yarn Shelf Location",
		filters={"is_active": 1, "location_code": ["!=", DEFECTIVE_YARN_LOCATION]},
		fields=["location_code", "zone", "rack", "shelf_level", "row_index", "col_index", "display_label"],
		order_by="zone asc, row_index asc, col_index asc, location_code asc",
		limit_page_length=500,
	)
	stocked = _get_readable_list(
		"Yarn Record",
		filters={
			"is_stocked": 1,
			"is_closed": 0,
			"shelf_location": ["!=", ""],
			"current_stock_weight_kg": [">", 0],
		},
		fields=["shelf_location", "style_no", "composition_summary", "current_stock_weight_kg"],
		limit_page_length=0,
	)
	by_loc: dict[str, list[dict]] = {}
	for r in stocked:
		if r.get("shelf_location"):
			by_loc.setdefault(r["shelf_location"], []).append(r)

	for loc in locations:
		items = by_loc.get(loc["location_code"], [])
		loc["item_count"] = len(items)
		loc["summary_text"] = "、".join(
			f"{x.get('style_no') or ''}-{x.get('composition_summary') or ''}"[:18] for x in items[:2]
		)
	return locations
