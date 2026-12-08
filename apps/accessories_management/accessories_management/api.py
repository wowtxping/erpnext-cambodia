"""Dashboard & shelf map APIs for Accessories Management."""

from __future__ import annotations

import json

import frappe
from frappe import _

from accessories_management.accessories_management.utils import fetch_po_snapshot, file_url_to_data_uri
from accessories_management.domain.constants import (
	DEFECTIVE_CABINET_LOCATION,
	DEFECTIVE_DISPOSITIONS,
	ISSUE_DRAFT,
	ISSUE_WAIT_SIGN,
	LIFE_IN_STOCK,
	LIFE_ISSUED_OUT,
	LIFE_PARTIAL_ISSUED,
	LIFE_WAIT_CARD,
	LIFE_WAIT_PUTAWAY,
	QC_APPROVED_STATUSES,
	QC_DRAFT,
	QC_FAIL,
	QC_PENDING,
	QC_WAIT_QA,
	RETURN_DRAFT,
	RETURN_WAIT_SIGN,
)
from accessories_management.domain.sizes import normalize_category_breakdown
from accessories_management.domain.workflow import (
	can_qa,
	can_qc,
	can_supervise,
	derive_style_lifecycle_status,
	evaluate_style_arrival_completeness,
	is_style_kit_complete,
	po_requires_label_stage,
	validate_defective_entry,
)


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


def _compute_uncompleted_label_styles() -> list[dict]:
	"""Return active Production Orders that require 车唛 and have not completed 车唛."""
	pos = _get_readable_list(
		"Production Order",
		filters={"is_completed": 0},
		fields=["name", "style_no", "customer", "process", "qty", "delivery_date"],
		limit_page_length=2000,
	)
	label_pos = [po for po in pos if po_requires_label_stage(po.get("process"))]
	if not label_pos:
		return []

	po_names = [po["name"] for po in label_pos]
	completed_set: set[str] = set()

	if frappe.db.exists("DocType", "Completion Order"):
		if not frappe.has_permission("Completion Order", "read"):
			return []
		cos = frappe.get_list(
			"Completion Order",
			filters={"production_order": ["in", po_names]},
			fields=["name", "production_order", "overall_status"],
			limit_page_length=2000,
		)
		co_names = [c["name"] for c in cos]
		co_by_po = {c["production_order"]: c for c in cos}
		label_done_cos: set[str] = set()
		if co_names:
			stages = frappe.get_list(
				"Completion Order Stage",
				parent_doctype="Completion Order",
				filters={
					"parenttype": "Completion Order",
					"parentfield": "stages",
					"parent": ["in", co_names],
					"department": "车唛",
					"stage_status": ["in", ["已完工", "已跳过", "不适用"]],
				},
				fields=["parent"],
				limit_page_length=2000,
			)
			label_done_cos = {s["parent"] for s in stages}

		for po_name, co in co_by_po.items():
			if co.get("overall_status") == "已完成" or co["name"] in label_done_cos:
				completed_set.add(po_name)

	return [po for po in label_pos if po["name"] not in completed_set]


def _matches_state_filter(rec: dict, state_filter: str) -> bool:
	sf = (state_filter or "in_production").strip()
	is_closed = int(rec.get("is_closed") or 0)
	life = rec.get("lifecycle_status") or ""
	if sf == "all":
		return True
	if sf == "in_production":
		return not is_closed
	if sf == "pending_qc":
		return not is_closed and rec.get("qc_status") in (QC_PENDING, QC_DRAFT, QC_WAIT_QA)
	if sf == "pending_card":
		return not is_closed and life == LIFE_WAIT_CARD
	if sf == "pending_putaway":
		return not is_closed and life == LIFE_WAIT_PUTAWAY
	if sf == "in_stock":
		return not is_closed and life in (LIFE_IN_STOCK, LIFE_PARTIAL_ISSUED)
	if sf == "issued":
		return not is_closed and life in (LIFE_PARTIAL_ISSUED, LIFE_ISSUED_OUT)
	if sf == "closed":
		return bool(is_closed)
	return not is_closed


@frappe.whitelist()
def get_dashboard_data(
	customer: str = "",
	style_no: str = "",
	accessory_type: str = "",
	state_filter: str = "in_production",
) -> dict:
	frappe.has_permission("Accessory Record", "read", throw=True)
	uncompleted_label_pos = _compute_uncompleted_label_styles()

	cust_raw = (customer or "").strip()
	style_raw = (style_no or "").strip()
	type_q = (accessory_type or "").strip()
	sf = (state_filter or "in_production").strip()

	record_fields = [
		"name",
		"production_order",
		"style_no",
		"customer",
		"accessory_type",
		"spec_note",
		"batch_no",
		"receipt_date",
		"doc_qty",
		"received_qty",
		"issued_qty",
		"returned_qty",
		"current_stock_qty",
		"uom",
		"qc_status",
		"trim_card",
		"trim_card_status",
		"is_stocked",
		"shelf_location",
		"lifecycle_status",
		"is_closed",
		"category_breakdown_json",
	]

	db_filters: dict = {}
	if sf == "closed":
		db_filters["is_closed"] = 1
	elif sf != "all":
		db_filters["is_closed"] = 0
	if cust_raw:
		db_filters["customer"] = ["like", f"%{cust_raw}%"]
	if type_q:
		db_filters["accessory_type"] = type_q

	or_filters = None
	if style_raw:
		or_filters = [
			["style_no", "like", f"%{style_raw}%"],
			["production_order", "like", f"%{style_raw}%"],
		]

	queried_records = frappe.get_list(
		"Accessory Record",
		filters=db_filters,
		or_filters=or_filters,
		fields=record_fields,
		order_by="receipt_date desc, modified desc",
		limit_page_length=2000,
	)

	if not cust_raw and not style_raw and not type_q and sf not in ("all", "closed"):
		active_records = queried_records
	else:
		active_records = frappe.get_list(
			"Accessory Record",
			filters={"is_closed": 0},
			fields=["production_order", "received_qty", "qc_status", "trim_card_status"],
			limit_page_length=5000,
		)

	active_by_po: dict[str, list[dict]] = {}
	for rec in active_records:
		active_by_po.setdefault(rec.get("production_order") or "", []).append(rec)

	manual_cards = {
		c["production_order"]: bool(int(c.get("manual_kit_complete") or 0))
		for c in _get_readable_list(
			"Accessory Trim Card",
			fields=["production_order", "manual_kit_complete"],
			limit_page_length=2000,
		)
	}

	kit_complete_pos: list[str] = []
	pending_qc_pos: list[str] = []
	for po_name, recs in active_by_po.items():
		if is_style_kit_complete(recs, manual_kit_complete=manual_cards.get(po_name, False)):
			kit_complete_pos.append(po_name)
		if any(
			int(r.get("received_qty") or 0) > 0 and r.get("qc_status") in (QC_PENDING, QC_DRAFT, QC_WAIT_QA)
			for r in recs
		):
			pending_qc_pos.append(po_name)

	pending_issue_count = _count_readable(
		"Accessory Issue",
		filters={"issue_status": ["in", [ISSUE_DRAFT, ISSUE_WAIT_SIGN]]},
	)
	pending_return_count = _count_readable(
		"Accessory Return",
		filters={"return_status": ["in", [RETURN_DRAFT, RETURN_WAIT_SIGN]]},
	)

	cust_q = cust_raw.lower()
	style_q = style_raw.lower()

	filtered_records = []
	for rec in queried_records:
		if cust_q and cust_q not in (rec.get("customer") or "").lower():
			continue
		if style_q and style_q not in (rec.get("style_no") or "").lower() and style_q not in (rec.get("production_order") or "").lower():
			continue
		if type_q and rec.get("accessory_type") != type_q:
			continue
		if not _matches_state_filter(rec, sf):
			continue
		filtered_records.append(rec)

	by_shelf: dict[str, list[dict]] = {}
	for rec in filtered_records:
		loc = rec.get("shelf_location") or ""
		if loc and int(rec.get("is_stocked") or 0):
			by_shelf.setdefault(loc, []).append(rec)

	locations = _get_readable_list(
		"Accessory Shelf Location",
		filters={"is_active": 1, "location_code": ["!=", DEFECTIVE_CABINET_LOCATION]},
		fields=["name", "location_code", "zone", "rack", "shelf_level", "row_index", "col_index", "display_label"],
		order_by="col_index asc, row_index asc, zone asc, location_code asc",
		limit_page_length=500,
	)
	for loc in locations:
		loc["items"] = by_shelf.get(loc["location_code"], [])

	if not cust_raw and not style_raw and not type_q:
		customers = sorted({r["customer"] for r in queried_records if r.get("customer")})
	else:
		cust_rows = frappe.get_list(
			"Accessory Record",
			filters={"customer": ["is", "set"]},
			fields=["customer"],
			group_by="customer",
			limit_page_length=500,
		)
		customers = sorted({r["customer"] for r in cust_rows if r.get("customer")})
	accessory_types = _get_readable_list(
		"Accessory Type",
		filters={"is_active": 1},
		pluck="type_name",
		order_by="sort_order asc, type_name asc",
		limit_page_length=200,
	)

	return {
		"kpis": {
			"uncompleted_label_styles_count": len(uncompleted_label_pos),
			"kit_complete_styles_count": len(kit_complete_pos),
			"pending_qc_styles_count": len(pending_qc_pos),
			"pending_issue_count": int(pending_issue_count or 0),
			"pending_return_count": int(pending_return_count or 0),
		},
		"uncompleted_label_orders": uncompleted_label_pos[:100],
		"shelf_locations": locations,
		"records": filtered_records,
		"filters": {
			"customers": customers,
			"accessory_types": accessory_types,
		},
	}


@frappe.whitelist()
def get_shelf_map_for_picker() -> list[dict]:
	frappe.has_permission("Accessory Shelf Location", "read", throw=True)
	locations = frappe.get_list(
		"Accessory Shelf Location",
		filters={"is_active": 1, "location_code": ["!=", DEFECTIVE_CABINET_LOCATION]},
		fields=["location_code", "zone", "rack", "shelf_level", "row_index", "col_index", "display_label"],
		order_by="col_index asc, row_index asc, zone asc, location_code asc",
		limit_page_length=500,
	)
	stocked = _get_readable_list(
		"Accessory Record",
		filters={"is_stocked": 1, "is_closed": 0, "shelf_location": ["is", "set"]},
		fields=["shelf_location", "style_no", "accessory_type", "current_stock_qty"],
		limit_page_length=5000,
	)
	by_loc: dict[str, list[dict]] = {}
	for r in stocked:
		if r.get("shelf_location"):
			by_loc.setdefault(r["shelf_location"], []).append(r)

	for loc in locations:
		items = by_loc.get(loc["location_code"], [])
		loc["item_count"] = len(items)
		loc["summary_text"] = "、".join(
			f"{x.get('style_no') or ''}-{x.get('accessory_type') or ''}"[:18] for x in items[:2]
		)
	return locations


@frappe.whitelist()
def get_home_summary() -> dict:
	"""Return lightweight counts for mobile home card badges."""
	in_stock_count = _count_readable(
		"Accessory Record",
		filters={"is_closed": 0, "lifecycle_status": ["in", [LIFE_IN_STOCK, LIFE_PARTIAL_ISSUED]]},
	)
	# 主页“辅料看板”卡片显示的是在库款号数（有在库辅料的生产单 / 款号个数），不是记录条数。
	in_stock_style_rows = _get_readable_list(
		"Accessory Record",
		filters={
			"is_closed": 0,
			"lifecycle_status": ["in", [LIFE_IN_STOCK, LIFE_PARTIAL_ISSUED]],
			"production_order": ["is", "set"],
		},
		fields=["production_order"],
		group_by="production_order",
		order_by=None,
		limit_page_length=0,
	)
	in_stock_style_count = len({r.get("production_order") for r in in_stock_style_rows if r.get("production_order")})
	pending_qc_count = _count_readable(
		"Accessory Record",
		filters={"is_closed": 0, "received_qty": [">", 0], "qc_status": ["in", [QC_PENDING, QC_DRAFT, QC_WAIT_QA]]},
	)
	pending_card_count = _count_readable(
		"Accessory Record",
		filters={"is_closed": 0, "lifecycle_status": LIFE_WAIT_CARD},
	)
	pending_issue_count = _count_readable(
		"Accessory Issue",
		filters={"issue_status": ["in", [ISSUE_DRAFT, ISSUE_WAIT_SIGN]]},
	)
	pending_return_count = _count_readable(
		"Accessory Return",
		filters={"return_status": ["in", [RETURN_DRAFT, RETURN_WAIT_SIGN]]},
	)
	batch_failed_count = _count_readable(
		"Accessory Record",
		filters={"qc_status": QC_FAIL},
	)
	sporadic_pending_count = (
		_count_readable("Accessory Defective Record", filters={"disposition_status": "待处理"})
		if frappe.db.exists("DocType", "Accessory Defective Record")
		else 0
	)
	return {
		"in_stock_count": int(in_stock_count or 0),
		"in_stock_style_count": int(in_stock_style_count or 0),
		"pending_qc_count": int(pending_qc_count or 0),
		"pending_card_count": int(pending_card_count or 0),
		"pending_issue_count": int(pending_issue_count or 0),
		"pending_return_count": int(pending_return_count or 0),
		"defective_total_count": int(batch_failed_count or 0) + int(sporadic_pending_count or 0),
	}


@frappe.whitelist()
def get_defective_accessories(
	style_no: str = "",
	customer: str = "",
	accessory_type: str = "",
	disposition_filter: str = "all",
) -> dict:
	"""Return AQL batch-failed trims (first) and QC-recorded sporadic defective trims."""
	style_q = (style_no or "").strip().lower()
	cust_q = (customer or "").strip().lower()
	type_q = (accessory_type or "").strip()
	disp_q = (disposition_filter or "all").strip()

	def _matches(row: dict) -> bool:
		if style_q and style_q not in (row.get("style_no") or "").lower() and style_q not in (row.get("production_order") or "").lower():
			return False
		if cust_q and cust_q not in (row.get("customer") or "").lower():
			return False
		if type_q and row.get("accessory_type") != type_q:
			return False
		return True

	failed_records = _get_readable_list(
		"Accessory Record",
		filters={"qc_status": QC_FAIL},
		fields=[
			"name",
			"production_order",
			"style_no",
			"customer",
			"accessory_type",
			"spec_note",
			"batch_no",
			"receipt_date",
			"received_qty",
			"uom",
			"qc_status",
			"latest_inspection",
			"shelf_location",
			"is_closed",
		],
		order_by="receipt_date desc, modified desc",
		limit_page_length=1000,
	)

	insp_names = [r["latest_inspection"] for r in failed_records if r.get("latest_inspection")]
	insp_map: dict[str, dict] = {}
	if insp_names:
		for insp in _get_readable_list(
			"Accessory Quality Inspection",
			filters={"name": ["in", insp_names]},
			fields=[
				"name",
				"inspection_date",
				"lot_qty",
				"aql_sample_size",
				"sample_size",
				"critical_count",
				"major_count",
				"minor_count",
				"qc_verdict",
				"qa_remarks",
				"qa_signed_by_name",
			],
			limit_page_length=1000,
		):
			insp_map[insp["name"]] = insp

	batch_failed_items: list[dict] = []
	for rec in failed_records:
		if not _matches(rec):
			continue
		insp = insp_map.get(rec.get("latest_inspection") or "", {})
		batch_failed_items.append(
			{
				**rec,
				"storage_location": DEFECTIVE_CABINET_LOCATION,
				"inspection_date": insp.get("inspection_date") or rec.get("receipt_date"),
				"aql_sample_size": insp.get("sample_size") or insp.get("aql_sample_size") or 0,
				"critical_count": int(insp.get("critical_count") or 0),
				"major_count": int(insp.get("major_count") or 0),
				"minor_count": int(insp.get("minor_count") or 0),
				"qc_verdict": insp.get("qc_verdict") or "FAIL",
				"qa_remarks": insp.get("qa_remarks") or "",
				"qa_signed_by_name": insp.get("qa_signed_by_name") or "",
			}
		)

	sporadic_raw = (
		_get_readable_list(
			"Accessory Defective Record",
			fields=[
				"name",
				"production_order",
				"style_no",
				"customer",
				"accessory_type",
				"uom",
				"defective_qty",
				"storage_location",
				"found_date",
				"source_type",
				"disposition_status",
				"defect_reason",
				"photo",
				"recorded_by_name",
				"related_record",
				"related_inspection",
			],
			order_by="found_date desc, creation desc",
			limit_page_length=1000,
		)
		if frappe.db.exists("DocType", "Accessory Defective Record")
		else []
	)

	sporadic_items: list[dict] = []
	for row in sporadic_raw:
		if not _matches(row):
			continue
		if disp_q != "all" and row.get("disposition_status") != disp_q:
			continue
		row["storage_location"] = DEFECTIVE_CABINET_LOCATION
		sporadic_items.append(row)

	customers = sorted({r["customer"] for r in [*failed_records, *sporadic_raw] if r.get("customer")})
	accessory_types = _get_readable_list(
		"Accessory Type",
		filters={"is_active": 1},
		pluck="type_name",
		order_by="sort_order asc, type_name asc",
		limit_page_length=200,
	)
	roles = frappe.get_roles()

	return {
		"batch_failed_items": batch_failed_items,
		"sporadic_items": sporadic_items,
		"summary": {
			"batch_failed_count": len(batch_failed_items),
			"batch_failed_qty": sum(int(x.get("received_qty") or 0) for x in batch_failed_items),
			"sporadic_count": len(sporadic_items),
			"sporadic_qty": sum(int(x.get("defective_qty") or 0) for x in sporadic_items),
			"storage_location": DEFECTIVE_CABINET_LOCATION,
		},
		"filters": {
			"customers": customers,
			"accessory_types": accessory_types,
			"dispositions": list(DEFECTIVE_DISPOSITIONS),
		},
		"can_add": can_qc(roles) or can_qa(roles),
	}


@frappe.whitelist()
def create_sporadic_defective_record(
	production_order: str,
	accessory_type: str,
	defective_qty,
	defect_reason: str = "",
	photo: str = "",
	found_date: str | None = None,
) -> dict:
	roles = frappe.get_roles()
	if not (can_qc(roles) or can_qa(roles)):
		frappe.throw(_("仅辅料仓库 QC、QA 或主管可登记不合格辅料"), frappe.PermissionError)

	try:
		validated = validate_defective_entry(defective_qty, DEFECTIVE_CABINET_LOCATION)
	except ValueError as exc:
		frappe.throw(str(exc))

	doc = frappe.get_doc(
		{
			"doctype": "Accessory Defective Record",
			"production_order": (production_order or "").strip(),
			"accessory_type": (accessory_type or "").strip(),
			"defective_qty": validated["defective_qty"],
			"storage_location": DEFECTIVE_CABINET_LOCATION,
			"found_date": found_date or frappe.utils.today(),
			"source_type": "零星发现",
			"disposition_status": "待处理",
			"defect_reason": (defect_reason or "").strip(),
			"photo": (photo or "").strip(),
		}
	)
	doc.insert()
	return doc.as_dict()


@frappe.whitelist()
def update_defective_disposition(
	name: str,
	disposition_status: str,
	defect_reason: str | None = None,
) -> dict:
	roles = frappe.get_roles()
	if not (can_qc(roles) or can_qa(roles)):
		frappe.throw(_("仅辅料仓库 QC、QA 或主管可更新处理状态"), frappe.PermissionError)

	status = (disposition_status or "").strip()
	if status not in DEFECTIVE_DISPOSITIONS:
		frappe.throw(_("无效的处理状态: {0}").format(status))

	doc = frappe.get_doc("Accessory Defective Record", name)
	doc.check_permission("write")
	doc.disposition_status = status
	if defect_reason is not None:
		doc.defect_reason = defect_reason.strip()
	doc.save()
	return doc.as_dict()


def _get_manual_status_map(po_names: list[str] | None = None) -> dict[str, dict]:
	if not frappe.db.exists("DocType", "Accessory Style Status"):
		return {}
	filters = {"production_order": ["in", po_names]} if po_names is not None else {}
	if po_names is not None and not po_names:
		return {}
	rows = _get_readable_list(
		"Accessory Style Status",
		filters=filters,
		fields=[
			"name",
			"production_order",
			"manual_arrived_complete",
			"confirmed_by",
			"confirmed_by_name",
			"confirmed_on",
			"pp_line_arrived",
			"pp_line_marked_by_name",
			"pp_line_marked_on",
			"remarks",
		],
		limit_page_length=2000,
	)
	return {r["production_order"]: r for r in rows if r.get("production_order")}


def _get_po_meta_map(po_names: list[str]) -> dict[str, dict]:
	if not po_names:
		return {}
	rows = _get_readable_list(
		"Production Order",
		filters={"name": ["in", po_names]},
		fields=["name", "style_no", "customer", "qty", "factory", "delivery_date", "process"],
		limit_page_length=2000,
	)
	return {r["name"]: r for r in rows if r.get("name")}


def _serialize_inspection_doc(doc, defect_meta_map: dict[str, dict] | None = None) -> dict:
	dmap = defect_meta_map or {}
	defect_rows = []
	for row in doc.get("defect_log") or []:
		dmeta = dmap.get(row.get("defect") or "", {})
		defect_rows.append(
			{
				"name": row.get("name"),
				"item_no": int(row.get("item_no") or 1),
				"is_child": int(row.get("is_child") or 0),
				"defect": row.get("defect") or "",
				"defect_name": row.get("defect_name") or dmeta.get("defect_name_zh") or "",
				"defect_name_zh": dmeta.get("defect_name_zh") or row.get("defect_name") or "",
				"defect_name_en": dmeta.get("defect_name_en") or "",
				"defect_name_km": dmeta.get("defect_name_km") or "",
				"category": row.get("category") or dmeta.get("category") or "Major",
				"qty": int(row.get("qty") or 1),
				"defect_qty": int(row.get("defect_qty") or 1),
				"photo": row.get("photo") or "",
				"remark": row.get("remark") or "",
			}
		)
	return {
		"name": doc.get("name"),
		"accessory_record": doc.get("accessory_record"),
		"production_order": doc.get("production_order"),
		"style_no": doc.get("style_no"),
		"customer": doc.get("customer"),
		"accessory_type": doc.get("accessory_type"),
		"spec_note": doc.get("spec_note") or "",
		"inspection_date": str(doc.get("inspection_date")) if doc.get("inspection_date") else "",
		"inspection_level": doc.get("inspection_level") or "II",
		"lot_qty": int(doc.get("lot_qty") or 0),
		"aql_sample_size": int(doc.get("aql_sample_size") or 0),
		"sample_size": int(doc.get("sample_size") or 0),
		"aql_major": float(doc.get("aql_major") or 2.5),
		"aql_minor": float(doc.get("aql_minor") or 4.0),
		"ac_major": int(doc.get("ac_major") or 0),
		"re_major": int(doc.get("re_major") or 1),
		"ac_minor": int(doc.get("ac_minor") or 0),
		"re_minor": int(doc.get("re_minor") or 1),
		"critical_count": int(doc.get("critical_count") or 0),
		"major_count": int(doc.get("major_count") or 0),
		"minor_count": int(doc.get("minor_count") or 0),
		"total_defective_pcs": int(doc.get("total_defective_pcs") or 0),
		"total_defect_points": int(doc.get("total_defect_points") or 0),
		"qc_verdict": doc.get("qc_verdict") or "",
		"inspection_status": doc.get("inspection_status") or QC_DRAFT,
		"qc_signature": doc.get("qc_signature") or "",
		"qc_signed_by_name": doc.get("qc_signed_by_name") or "",
		"qc_signed_on": str(doc.get("qc_signed_on")) if doc.get("qc_signed_on") else "",
		"qa_decision": doc.get("qa_decision") or "",
		"qa_remarks": doc.get("qa_remarks") or "",
		"qa_signature": doc.get("qa_signature") or "",
		"qa_signed_by_name": doc.get("qa_signed_by_name") or "",
		"qa_signed_on": str(doc.get("qa_signed_on")) if doc.get("qa_signed_on") else "",
		"defect_log": defect_rows,
	}


def _load_defect_catalog() -> tuple[dict[str, dict], list[dict]]:
	if not frappe.db.exists("DocType", "Accessory Defect"):
		return {}, []
	rows = frappe.get_all(
		"Accessory Defect",
		fields=[
			"name",
			"defect_code",
			"defect_name_zh",
			"defect_name_en",
			"defect_name_km",
			"category",
			"applicable_category",
			"is_active",
		],
		order_by="sort_order asc, defect_code asc",
		limit_page_length=500,
	)
	meta_map = {r["name"]: r for r in rows}
	active = [r for r in rows if int(r.get("is_active") or 0)]
	return meta_map, active


def _get_defect_meta_map() -> dict[str, dict]:
	meta_map, _active = _load_defect_catalog()
	return meta_map


@frappe.whitelist()
def get_style_records_list(
	customer: str = "",
	style_no: str = "",
	status_filter: str = "all",
	arrival_filter: str = "all",
) -> dict:
	"""Return Accessory Records grouped by Production Order / Style with arrival completeness."""
	frappe.has_permission("Accessory Record", "read", throw=True)

	cust_raw = (customer or "").strip()
	style_raw = (style_no or "").strip()
	cust_q = cust_raw.lower()
	style_q = style_raw.lower()
	sf = (status_filter or "all").strip()
	af = (arrival_filter or "all").strip()

	db_filters: dict = {}
	if sf == "已退回结案":
		db_filters["is_closed"] = 1
	elif sf != "all":
		db_filters["is_closed"] = 0
	if cust_raw:
		db_filters["customer"] = ["like", f"%{cust_raw}%"]

	or_filters = None
	if style_raw:
		or_filters = [
			["style_no", "like", f"%{style_raw}%"],
			["production_order", "like", f"%{style_raw}%"],
		]

	all_records = frappe.get_list(
		"Accessory Record",
		filters=db_filters,
		or_filters=or_filters,
		fields=[
			"name",
			"production_order",
			"style_no",
			"customer",
			"order_qty",
			"accessory_type",
			"doc_qty",
			"received_qty",
			"issued_qty",
			"returned_qty",
			"current_stock_qty",
			"uom",
			"qc_status",
			"trim_card_status",
			"is_stocked",
			"shelf_location",
			"lifecycle_status",
			"is_closed",
			"receipt_date",
			"modified",
		],
		order_by="receipt_date desc, modified desc",
		limit_page_length=3000,
	)

	grouped: dict[str, list[dict]] = {}
	for rec in all_records:
		po = rec.get("production_order") or ""
		if po:
			grouped.setdefault(po, []).append(rec)

	po_names = list(grouped.keys())
	po_meta = _get_po_meta_map(po_names)
	manual_map = _get_manual_status_map(po_names)

	styles: list[dict] = []
	customers_set: set[str] = set()
	arrived_complete_styles = 0
	in_qc_styles = 0

	for po_name, recs in grouped.items():
		pm = po_meta.get(po_name, {})
		style_val = pm.get("style_no") or recs[0].get("style_no") or ""
		cust_val = pm.get("customer") or recs[0].get("customer") or ""
		order_qty = int(pm.get("qty") or recs[0].get("order_qty") or 0)
		if cust_val:
			customers_set.add(cust_val)

		mstatus = manual_map.get(po_name, {})
		manual_confirmed = bool(int(mstatus.get("manual_arrived_complete") or 0))
		arrival = evaluate_style_arrival_completeness(recs, order_qty, manual_confirmed=manual_confirmed)
		style_status = derive_style_lifecycle_status(recs)

		if arrival["is_arrived_complete"]:
			arrived_complete_styles += 1
		if style_status == "质检中":
			in_qc_styles += 1

		if cust_q and cust_q not in cust_val.lower():
			continue
		if style_q and style_q not in style_val.lower() and style_q not in po_name.lower():
			continue
		if sf != "all" and style_status != sf:
			continue
		if af == "complete" and not arrival["is_arrived_complete"]:
			continue
		if af == "incomplete" and arrival["is_arrived_complete"]:
			continue

		latest_receipt = max((str(r.get("receipt_date") or "") for r in recs), default="")
		latest_mod = max((str(r.get("modified") or "") for r in recs), default="")
		styles.append(
			{
				"production_order": po_name,
				"style_no": style_val,
				"customer": cust_val,
				"order_qty": order_qty,
				"delivery_date": str(pm.get("delivery_date") or "") if pm.get("delivery_date") else "",
				"lifecycle_status": style_status,
				"is_arrived_complete": arrival["is_arrived_complete"],
				"arrival_label": arrival["arrival_label"],
				"all_types_exceed_order": arrival["all_types_exceed_order"],
				"manual_confirmed": arrival["manual_confirmed"],
				"pp_line_arrived": bool(int(mstatus.get("pp_line_arrived") or 0)),
				"total_types": arrival["total_types"],
				"arrived_complete_types": arrival["arrived_complete_types"],
				"record_count": len(recs),
				"type_names": sorted(arrival["by_type"].keys()),
				"type_variances": {
					name: totals["received_qty"] - totals["doc_qty"] if totals["received_qty"] else 0
					for name, totals in arrival["by_type"].items()
				},
				"latest_receipt_date": latest_receipt,
				"latest_modified": latest_mod,
			}
		)

	styles.sort(key=lambda s: (s["latest_receipt_date"], s["latest_modified"]), reverse=True)
	if cust_raw or style_raw:
		cust_rows = frappe.get_list(
			"Accessory Record",
			filters={"customer": ["is", "set"]},
			fields=["customer"],
			group_by="customer",
			limit_page_length=500,
		)
		customers_list = sorted({r["customer"] for r in cust_rows if r.get("customer")})
	else:
		customers_list = sorted(customers_set)
	roles = frappe.get_roles()
	return {
		"styles": styles,
		"summary": {
			"total_styles": len(grouped),
			"arrived_complete_styles": arrived_complete_styles,
			"in_qc_styles": in_qc_styles,
		},
		"filters": {"customers": customers_list},
		"can_confirm": can_supervise(roles) or can_qc(roles) or can_qa(roles),
	}


@frappe.whitelist()
def get_style_records_detail(production_order: str) -> dict:
	"""Return per-accessory-type breakdown and arrival completeness for a single Production Order."""
	frappe.has_permission("Accessory Record", "read", throw=True)
	po_name = (production_order or "").strip()
	if not po_name:
		frappe.throw(_("请选择生产单 / 款号"))

	snap = fetch_po_snapshot(po_name)
	recs = frappe.get_list(
		"Accessory Record",
		filters={"production_order": po_name},
		fields=[
			"name",
			"production_order",
			"style_no",
			"customer",
			"order_qty",
			"accessory_type",
			"accessory_category",
			"spec_note",
			"batch_no",
			"receipt_date",
			"doc_qty",
			"received_qty",
			"variance_qty",
			"issued_qty",
			"returned_qty",
			"current_stock_qty",
			"uom",
			"qc_status",
			"latest_inspection",
			"trim_card",
			"trim_card_status",
			"is_stocked",
			"shelf_location",
			"lifecycle_status",
			"is_closed",
			"category_breakdown_json",
		],
		order_by="accessory_type asc, batch_no asc, creation asc",
		limit_page_length=500,
	)

	mstatus = _get_manual_status_map([po_name]).get(po_name, {})
	manual_confirmed = bool(int(mstatus.get("manual_arrived_complete") or 0))
	order_qty = int(snap.get("order_qty") or 0)
	arrival = evaluate_style_arrival_completeness(recs, order_qty, manual_confirmed=manual_confirmed)
	style_status = derive_style_lifecycle_status(recs)

	grouped_types: dict[str, list[dict]] = {}
	for r in recs:
		if int(r.get("is_closed") or 0):
			continue
		grouped_types.setdefault(r.get("accessory_type") or "未分类", []).append(r)

	type_items: list[dict] = []
	for atype, t_recs in grouped_types.items():
		tb = arrival["by_type"].get(atype, {})
		shelves = sorted({r["shelf_location"] for r in t_recs if r.get("shelf_location")})
		cat_breakdowns: list[dict] = []
		for r in t_recs:
			parsed_bd = []
			raw_bd = r.get("category_breakdown_json")
			if raw_bd:
				try:
					arr = json.loads(raw_bd) if isinstance(raw_bd, str) else raw_bd
					if isinstance(arr, list):
						parsed_bd = normalize_category_breakdown(arr)
				except (TypeError, ValueError):
					parsed_bd = []
			r["category_breakdown"] = parsed_bd
			cat_breakdowns.extend(parsed_bd)
		type_items.append(
			{
				"accessory_type": atype,
				"accessory_category": t_recs[0].get("accessory_category") or "",
				"uom": t_recs[0].get("uom") or "PCS",
				"order_qty": order_qty,
				"total_doc_qty": sum(int(r.get("doc_qty") or 0) for r in t_recs),
				"total_received_qty": int(tb.get("received_qty") or 0),
				"total_stock_qty": sum(int(r.get("current_stock_qty") or 0) for r in t_recs),
				"item_arrived_complete": bool(tb.get("item_arrived_complete")),
				"arrival_label": tb.get("arrival_label") or "未齐",
				"qc_status": t_recs[-1].get("qc_status") or "待检验",
				"trim_card_status": t_recs[-1].get("trim_card_status") or "未制卡",
				"lifecycle_status": derive_style_lifecycle_status(t_recs),
				"shelf_locations": shelves,
				"category_breakdowns": cat_breakdowns,
				"records": t_recs,
			}
		)

	roles = frappe.get_roles()
	return {
		"header": snap,
		"lifecycle_status": style_status,
		"arrival_summary": {
			"order_qty": arrival["order_qty"],
			"total_types": arrival["total_types"],
			"arrived_complete_types": arrival["arrived_complete_types"],
			"all_types_exceed_order": arrival["all_types_exceed_order"],
			"manual_confirmed": arrival["manual_confirmed"],
			"is_arrived_complete": arrival["is_arrived_complete"],
			"arrival_label": arrival["arrival_label"],
		},
		"manual_status": {
			"manual_arrived_complete": 1 if manual_confirmed else 0,
			"confirmed_by_name": mstatus.get("confirmed_by_name") or "",
			"confirmed_on": str(mstatus.get("confirmed_on") or "") if mstatus.get("confirmed_on") else "",
			"remarks": mstatus.get("remarks") or "",
		},
		"pp_line": {
			"arrived": bool(int(mstatus.get("pp_line_arrived") or 0)),
			"marked_by_name": mstatus.get("pp_line_marked_by_name") or "",
			"marked_on": str(mstatus.get("pp_line_marked_on") or "") if mstatus.get("pp_line_marked_on") else "",
		},
		"type_items": type_items,
		"closed_records": [r for r in recs if int(r.get("is_closed") or 0)],
		"can_confirm": can_supervise(roles) or can_qc(roles) or can_qa(roles),
	}


@frappe.whitelist()
def set_style_manual_arrival_complete(production_order: str, confirmed: int | bool = 1, remarks: str = "") -> dict:
	"""Toggle manual arrival completeness confirmation for a Production Order."""
	roles = frappe.get_roles()
	if not (can_supervise(roles) or can_qc(roles) or can_qa(roles)):
		frappe.throw(_("仅辅料主管、QC 或 QA 可确认辅料是否到齐"), frappe.PermissionError)

	po_name = (production_order or "").strip()
	if not po_name:
		frappe.throw(_("请选择生产单"))

	flag = 1 if int(confirmed or 0) else 0
	if frappe.db.exists("Accessory Style Status", po_name):
		doc = frappe.get_doc("Accessory Style Status", po_name)
		doc.check_permission("write")
	else:
		doc = frappe.new_doc("Accessory Style Status")
		doc.production_order = po_name

	doc.manual_arrived_complete = flag
	if remarks is not None:
		doc.remarks = (remarks or "").strip()
	if flag:
		doc.confirmed_by = frappe.session.user
		doc.confirmed_by_name = frappe.utils.get_fullname(frappe.session.user)
		doc.confirmed_on = frappe.utils.now_datetime()
	else:
		doc.confirmed_by = ""
		doc.confirmed_by_name = ""
		doc.confirmed_on = None

	if doc.is_new():
		doc.insert()
	else:
		doc.save()

	return get_style_records_detail(po_name)


@frappe.whitelist()
def set_style_pp_line_arrived(production_order: str, arrived: int | bool = 1) -> dict:
	"""Mark whether the PP line for a Production Order has arrived (status only, no quantity).

	Independent of accessory arrival: it can be set whether or not the accessories are complete.
	"""
	roles = frappe.get_roles()
	if not (can_supervise(roles) or can_qc(roles) or can_qa(roles)):
		frappe.throw(_("仅辅料主管、QC 或 QA 可登记 PP 线"), frappe.PermissionError)

	po_name = (production_order or "").strip()
	if not po_name:
		frappe.throw(_("请选择生产单"))

	flag = 1 if int(arrived or 0) else 0
	if frappe.db.exists("Accessory Style Status", po_name):
		doc = frappe.get_doc("Accessory Style Status", po_name)
		doc.check_permission("write")
	else:
		doc = frappe.new_doc("Accessory Style Status")
		doc.production_order = po_name

	doc.pp_line_arrived = flag
	if flag:
		doc.pp_line_marked_by = frappe.session.user
		doc.pp_line_marked_by_name = frappe.utils.get_fullname(frappe.session.user)
		doc.pp_line_marked_on = frappe.utils.now_datetime()
	else:
		doc.pp_line_marked_by = ""
		doc.pp_line_marked_by_name = ""
		doc.pp_line_marked_on = None

	if doc.is_new():
		doc.insert()
	else:
		doc.save()

	return get_style_records_detail(po_name)


@frappe.whitelist()
def get_style_qc_list(customer: str = "", style_no: str = "", qc_filter: str = "all") -> dict:
	"""Return styles that have received accessories ready for style-based AQL QC."""
	frappe.has_permission("Accessory Record", "read", throw=True)
	frappe.has_permission("Accessory Quality Inspection", "read", throw=True)

	recs = frappe.get_list(
		"Accessory Record",
		filters={"is_closed": 0, "received_qty": [">", 0]},
		fields=[
			"name",
			"production_order",
			"style_no",
			"customer",
			"order_qty",
			"accessory_type",
			"received_qty",
			"qc_status",
			"receipt_date",
			"modified",
		],
		order_by="receipt_date desc, modified desc",
		limit_page_length=3000,
	)

	grouped: dict[str, list[dict]] = {}
	for r in recs:
		po = r.get("production_order") or ""
		if po:
			grouped.setdefault(po, []).append(r)

	po_names = list(grouped.keys())
	all_by_po: dict[str, list[dict]] = {}
	if po_names:
		all_po_recs = frappe.get_list(
			"Accessory Record",
			filters={"is_closed": 0, "production_order": ["in", po_names]},
			fields=["name", "production_order", "accessory_type", "doc_qty", "received_qty", "is_closed", "uom"],
			limit_page_length=max(1000, len(po_names) * 30),
		)
		for ar in all_po_recs:
			po = ar.get("production_order") or ""
			if po:
				all_by_po.setdefault(po, []).append(ar)

	po_meta = _get_po_meta_map(po_names)
	manual_map = _get_manual_status_map(po_names)

	cust_q = (customer or "").strip().lower()
	style_q = (style_no or "").strip().lower()
	qf = (qc_filter or "all").strip()

	styles: list[dict] = []
	customers_set: set[str] = set()

	for po_name, rows in grouped.items():
		pm = po_meta.get(po_name, {})
		style_val = pm.get("style_no") or rows[0].get("style_no") or ""
		cust_val = pm.get("customer") or rows[0].get("customer") or ""
		order_qty = int(pm.get("qty") or rows[0].get("order_qty") or 0)
		if cust_val:
			customers_set.add(cust_val)

		manual_confirmed = bool(int(manual_map.get(po_name, {}).get("manual_arrived_complete") or 0))
		arrival = evaluate_style_arrival_completeness(
			all_by_po.get(po_name, rows),
			order_qty,
			manual_confirmed=manual_confirmed,
		)

		passed = sum(1 for r in rows if r.get("qc_status") in QC_APPROVED_STATUSES)
		failed = sum(1 for r in rows if r.get("qc_status") == QC_FAIL)
		wait_qa = sum(1 for r in rows if r.get("qc_status") == QC_WAIT_QA)
		pending = sum(1 for r in rows if r.get("qc_status") in (QC_PENDING, QC_DRAFT, ""))

		if failed > 0:
			overall_qc = "含不合格"
		elif pending == 0 and wait_qa == 0 and passed == len(rows):
			overall_qc = "全部合格"
		elif wait_qa > 0 and pending == 0:
			overall_qc = "待QA审核"
		elif pending < len(rows):
			overall_qc = "质检中"
		else:
			overall_qc = "待检验"

		if cust_q and cust_q not in cust_val.lower():
			continue
		if style_q and style_q not in style_val.lower() and style_q not in po_name.lower():
			continue
		if qf == "pending" and pending == 0 and wait_qa == 0:
			continue
		if qf == "wait_qa" and wait_qa == 0:
			continue
		if qf == "done" and overall_qc != "全部合格":
			continue
		if qf == "failed" and failed == 0:
			continue

		latest_receipt = max((str(r.get("receipt_date") or "") for r in rows), default="")
		latest_mod = max((str(r.get("modified") or "") for r in rows), default="")
		styles.append(
			{
				"production_order": po_name,
				"style_no": style_val,
				"customer": cust_val,
				"order_qty": order_qty,
				"total_items": len(rows),
				"passed_count": passed,
				"failed_count": failed,
				"wait_qa_count": wait_qa,
				"pending_count": pending,
				"overall_qc_status": overall_qc,
				"arrival_label": arrival["arrival_label"],
				"is_arrived_complete": arrival["is_arrived_complete"],
				"type_names": sorted({r.get("accessory_type") or "" for r in rows if r.get("accessory_type")}),
				"latest_receipt_date": latest_receipt,
				"latest_modified": latest_mod,
			}
		)

	styles.sort(key=lambda s: (s["latest_receipt_date"], s["latest_modified"]), reverse=True)
	return {"styles": styles, "filters": {"customers": sorted(customers_set)}}


def _load_style_qc_bundle(production_order: str, auto_create: bool = False) -> dict:
	from accessories_management.accessories_management.doctype.accessory_quality_inspection.accessory_quality_inspection import (
		get_or_create_inspection,
	)

	po_name = (production_order or "").strip()
	if not po_name:
		frappe.throw(_("请选择生产单 / 款号"))

	snap = fetch_po_snapshot(po_name)
	all_po_recs = frappe.get_list(
		"Accessory Record",
		filters={"production_order": po_name, "is_closed": 0},
		fields=[
			"name",
			"production_order",
			"style_no",
			"customer",
			"order_qty",
			"accessory_type",
			"accessory_category",
			"spec_note",
			"batch_no",
			"receipt_date",
			"doc_qty",
			"received_qty",
			"uom",
			"qc_status",
			"latest_inspection",
			"is_closed",
		],
		order_by="accessory_type asc, batch_no asc, creation asc",
		limit_page_length=500,
	)
	recs = [r for r in all_po_recs if int(r.get("received_qty") or 0) > 0]

	defect_meta_map, active_defects = _load_defect_catalog()
	can_create_qi = frappe.has_permission("Accessory Quality Inspection", "create")

	rec_names = [r["name"] for r in recs]
	insp_fields = [
		"name",
		"accessory_record",
		"production_order",
		"style_no",
		"customer",
		"accessory_type",
		"spec_note",
		"inspection_date",
		"inspection_level",
		"lot_qty",
		"aql_sample_size",
		"sample_size",
		"aql_major",
		"aql_minor",
		"ac_major",
		"re_major",
		"ac_minor",
		"re_minor",
		"critical_count",
		"major_count",
		"minor_count",
		"total_defective_pcs",
		"total_defect_points",
		"qc_verdict",
		"inspection_status",
		"qc_signature",
		"qc_signed_by_name",
		"qc_signed_on",
		"qa_decision",
		"qa_remarks",
		"qa_signature",
		"qa_signed_by_name",
		"qa_signed_on",
	]
	insp_by_name: dict[str, dict] = {}
	latest_by_rec: dict[str, dict] = {}
	if rec_names:
		all_insps = frappe.get_list(
			"Accessory Quality Inspection",
			filters={"accessory_record": ["in", rec_names]},
			fields=insp_fields,
			order_by="creation desc",
			limit_page_length=max(500, len(rec_names) * 5),
		)
		for insp_row in all_insps:
			insp_by_name[insp_row["name"]] = insp_row
			rec_id = insp_row.get("accessory_record") or ""
			if rec_id and rec_id not in latest_by_rec:
				latest_by_rec[rec_id] = insp_row

	resolved_insp_by_rec: dict[str, dict | None] = {}
	resolved_insp_names: list[str] = []
	for rec in recs:
		insp_name = rec.get("latest_inspection") or ""
		insp_doc = insp_by_name.get(insp_name) if insp_name else None
		if not insp_doc:
			insp_doc = latest_by_rec.get(rec["name"])
			insp_name = insp_doc["name"] if insp_doc else ""
		if not insp_name and auto_create and can_create_qi:
			insp_name = get_or_create_inspection(rec["name"])
			if insp_name:
				rows = frappe.get_list(
					"Accessory Quality Inspection",
					filters={"name": insp_name},
					fields=insp_fields,
					limit_page_length=1,
				)
				if rows:
					insp_doc = rows[0]
					insp_by_name[insp_name] = insp_doc
		resolved_insp_by_rec[rec["name"]] = insp_doc
		if insp_doc and insp_doc.get("name"):
			resolved_insp_names.append(insp_doc["name"])

	defect_rows_by_parent: dict[str, list] = {}
	if resolved_insp_names:
		child_rows = frappe.get_all(
			"Accessory Defect Log",
			filters={
				"parenttype": "Accessory Quality Inspection",
				"parentfield": "defect_log",
				"parent": ["in", resolved_insp_names],
			},
			fields=[
				"name",
				"parent",
				"idx",
				"item_no",
				"is_child",
				"defect",
				"defect_name",
				"category",
				"qty",
				"defect_qty",
				"photo",
				"remark",
			],
			order_by="idx asc",
			limit_page_length=max(1000, len(resolved_insp_names) * 50),
		)
		for crow in child_rows:
			defect_rows_by_parent.setdefault(crow["parent"], []).append(crow)

	items: list[dict] = []
	for rec in recs:
		insp_doc = resolved_insp_by_rec.get(rec["name"])
		insp_data = None
		if insp_doc:
			insp_doc["defect_log"] = defect_rows_by_parent.get(insp_doc["name"], [])
			insp_data = _serialize_inspection_doc(insp_doc, defect_meta_map)

		items.append(
			{
				"record": rec,
				"inspection": insp_data,
			}
		)

	mstatus = _get_manual_status_map([po_name]).get(po_name, {})
	manual_confirmed = bool(int(mstatus.get("manual_arrived_complete") or 0))
	arrival = evaluate_style_arrival_completeness(all_po_recs, snap.get("order_qty"), manual_confirmed=manual_confirmed)
	all_completed = bool(items) and all(
		(it.get("inspection") or {}).get("inspection_status") in (*QC_APPROVED_STATUSES, QC_FAIL)
		for it in items
	)

	return {
		"header": snap,
		"arrival_summary": arrival,
		"items": items,
		"all_completed": all_completed,
		"defect_meta_map": defect_meta_map,
		"active_defects": active_defects,
	}


@frappe.whitelist()
def get_style_qc_workspace(production_order: str) -> dict:
	"""Return all per-accessory AQL QC cards for a Production Order (auto-creating missing drafts)."""
	frappe.has_permission("Accessory Record", "read", throw=True)
	frappe.has_permission("Accessory Quality Inspection", "read", throw=True)

	bundle = _load_style_qc_bundle(production_order, auto_create=True)
	roles = frappe.get_roles()
	return {
		"header": bundle["header"],
		"arrival_summary": {
			"order_qty": bundle["arrival_summary"]["order_qty"],
			"total_types": bundle["arrival_summary"]["total_types"],
			"arrived_complete_types": bundle["arrival_summary"]["arrived_complete_types"],
			"is_arrived_complete": bundle["arrival_summary"]["is_arrived_complete"],
			"arrival_label": bundle["arrival_summary"]["arrival_label"],
		},
		"items": bundle["items"],
		"all_completed": bundle["all_completed"],
		"active_defects": bundle["active_defects"],
		"can_qc": can_qc(roles),
		"can_qa": can_qa(roles),
	}


@frappe.whitelist()
def add_inspection_defect(
	inspection_name: str,
	defect: str,
	qty: int = 1,
	defect_qty: int | None = None,
	photo: str = "",
	remark: str = "",
) -> dict:
	"""Append a defect row (with optional uploaded photo) to an Accessory Quality Inspection and auto-save."""
	doc = frappe.get_doc("Accessory Quality Inspection", inspection_name)
	doc.check_permission("write")
	if not can_qc(frappe.get_roles()):
		frappe.throw(_("仅辅料 QC 或仓库主管可添加质检疵点"), frappe.PermissionError)
	if (doc.inspection_status or QC_DRAFT) != QC_DRAFT:
		frappe.throw(_("仅草稿状态的质检单可添加疵点"))

	defect_code = (defect or "").strip()
	if not defect_code or not frappe.db.exists("Accessory Defect", defect_code):
		frappe.throw(_("无效的辅料疵点代码: {0}").format(defect_code))

	next_item_no = 1
	for row in doc.defect_log or []:
		if not int(row.is_child or 0) and int(row.item_no or 0) > 0:
			next_item_no = max(next_item_no, int(row.item_no) + max(1, int(row.qty or 1)))

	qty_n = max(1, frappe.utils.cint(qty) or 1)
	dqty_n = max(qty_n, frappe.utils.cint(defect_qty) or qty_n)
	dinfo = frappe.db.get_value("Accessory Defect", defect_code, ["defect_name_zh", "category"], as_dict=True) or {}

	doc.append(
		"defect_log",
		{
			"item_no": next_item_no,
			"is_child": 0,
			"defect": defect_code,
			"defect_name": dinfo.get("defect_name_zh") or defect_code,
			"category": dinfo.get("category") or "Major",
			"qty": qty_n,
			"defect_qty": dqty_n,
			"photo": (photo or "").strip(),
			"remark": (remark or "").strip(),
		},
	)
	doc.save()
	return _serialize_inspection_doc(doc, _get_defect_meta_map())


@frappe.whitelist()
def delete_inspection_defect(inspection_name: str, row_name: str) -> dict:
	"""Delete a defect log row from a draft Accessory Quality Inspection and recalculate AQL verdict."""
	doc = frappe.get_doc("Accessory Quality Inspection", inspection_name)
	doc.check_permission("write")
	if not can_qc(frappe.get_roles()):
		frappe.throw(_("仅辅料 QC 或仓库主管可删除质检疵点"), frappe.PermissionError)
	if (doc.inspection_status or QC_DRAFT) != QC_DRAFT:
		frappe.throw(_("仅草稿状态的质检单可删除疵点"))

	target = (row_name or "").strip()
	target_row = next((r for r in (doc.defect_log or []) if r.name == target), None)
	if not target_row:
		frappe.throw(_("未找到对应的疵点明细行"))

	if not int(target_row.is_child or 0) and int(target_row.item_no or 0) > 0:
		parent_item_no = int(target_row.item_no)
		kept = [
			r
			for r in (doc.defect_log or [])
			if r.name != target and not (int(r.is_child or 0) and int(r.item_no or 0) == parent_item_no)
		]
	else:
		kept = [r for r in (doc.defect_log or []) if r.name != target]

	doc.set("defect_log", kept)
	doc.save()
	return _serialize_inspection_doc(doc, _get_defect_meta_map())


@frappe.whitelist()
def update_inspection_plan(
	inspection_name: str,
	inspection_level: str = "II",
	lot_qty: int = 0,
	sample_size: int = 0,
	aql_major: float = 2.5,
	aql_minor: float = 4.0,
) -> dict:
	"""Update AQL plan parameters on a draft Accessory Quality Inspection."""
	doc = frappe.get_doc("Accessory Quality Inspection", inspection_name)
	doc.check_permission("write")
	if not can_qc(frappe.get_roles()):
		frappe.throw(_("仅辅料 QC 或仓库主管可修改抽检参数"), frappe.PermissionError)
	if (doc.inspection_status or QC_DRAFT) != QC_DRAFT:
		frappe.throw(_("仅草稿状态的质检单可调整抽检参数"))

	doc.inspection_level = (inspection_level or "II").strip().upper()
	doc.lot_qty = frappe.utils.cint(lot_qty)
	doc.sample_size = frappe.utils.cint(sample_size)
	doc.aql_major = frappe.utils.flt(aql_major) or 2.5
	doc.aql_minor = frappe.utils.flt(aql_minor) or 4.0
	doc.save()
	return _serialize_inspection_doc(doc, _get_defect_meta_map())


def build_style_qc_report_context(production_order: str) -> dict:
	"""Build self-contained template context (with Base64 images) for merged style A4 PDF."""
	bundle = _load_style_qc_bundle(production_order, auto_create=False)
	img_map: dict[str, str] = {}
	all_defects: list[dict] = []
	photos: list[dict] = []

	total_lot_qty = 0
	total_sample_qty = 0
	total_critical = 0
	total_major = 0
	total_minor = 0
	passed_count = 0
	failed_count = 0
	qc_signatures: list[dict] = []
	qa_signatures: list[dict] = []
	seen_qc_sigs: set[tuple[str, str]] = set()
	seen_qa_sigs: set[tuple[str, str]] = set()

	for idx, entry in enumerate(bundle["items"], start=1):
		rec = entry["record"]
		insp = entry.get("inspection") or {}
		lot_n = int(insp.get("lot_qty") or rec.get("received_qty") or 0)
		samp_n = int(insp.get("sample_size") or 0)
		total_lot_qty += lot_n
		total_sample_qty += samp_n
		total_critical += int(insp.get("critical_count") or 0)
		total_major += int(insp.get("major_count") or 0)
		total_minor += int(insp.get("minor_count") or 0)

		st = insp.get("inspection_status") or rec.get("qc_status") or "待检验"
		if st in QC_APPROVED_STATUSES:
			passed_count += 1
		elif st == QC_FAIL:
			failed_count += 1

		entry["idx"] = idx
		for d in insp.get("defect_log") or []:
			all_defects.append(
				{
					"accessory_type": rec.get("accessory_type") or "",
					"spec_note": rec.get("spec_note") or "",
					**d,
				}
			)
			photo_url = d.get("photo") or ""
			if photo_url:
				if photo_url not in img_map:
					img_map[photo_url] = file_url_to_data_uri(photo_url)
				if img_map.get(photo_url):
					photos.append(
						{
							"url": photo_url,
							"accessory_type": rec.get("accessory_type") or "",
							"defect_name_zh": d.get("defect_name_zh") or d.get("defect_name") or "",
							"defect_name_en": d.get("defect_name_en") or "",
							"category": d.get("category") or "Major",
							"qty": d.get("qty") or 1,
						}
					)

		qc_sig = insp.get("qc_signature") or ""
		if qc_sig:
			if qc_sig not in img_map:
				img_map[qc_sig] = file_url_to_data_uri(qc_sig)
			key = (insp.get("qc_signed_by_name") or "", qc_sig)
			if key not in seen_qc_sigs and img_map.get(qc_sig):
				seen_qc_sigs.add(key)
				qc_signatures.append(
					{
						"name": insp.get("qc_signed_by_name") or "-",
						"on": insp.get("qc_signed_on") or "-",
						"url": qc_sig,
					}
				)

		qa_sig = insp.get("qa_signature") or ""
		if qa_sig:
			if qa_sig not in img_map:
				img_map[qa_sig] = file_url_to_data_uri(qa_sig)
			key = (insp.get("qa_signed_by_name") or "", qa_sig)
			if key not in seen_qa_sigs and img_map.get(qa_sig):
				seen_qa_sigs.add(key)
				qa_signatures.append(
					{
						"name": insp.get("qa_signed_by_name") or "-",
						"on": insp.get("qa_signed_on") or "-",
						"decision": insp.get("qa_decision") or "",
						"remarks": insp.get("qa_remarks") or "",
						"url": qa_sig,
					}
				)

	return {
		"header": bundle["header"],
		"arrival_summary": bundle["arrival_summary"],
		"items": bundle["items"],
		"defects": all_defects,
		"photos": photos,
		"img_map": img_map,
		"qc_signatures": qc_signatures,
		"qa_signatures": qa_signatures,
		"totals": {
			"item_count": len(bundle["items"]),
			"passed_count": passed_count,
			"failed_count": failed_count,
			"lot_qty": total_lot_qty,
			"sample_qty": total_sample_qty,
			"critical": total_critical,
			"major": total_major,
			"minor": total_minor,
			"defect_rows": len(all_defects),
			"photo_count": len(photos),
			"generated_on": frappe.utils.now_datetime().strftime("%Y-%m-%d %H:%M"),
		},
	}


@frappe.whitelist()
def download_style_qc_report_pdf(production_order: str) -> None:
	"""Render merged style A4 PDF report for all accessory inspections of a Production Order."""
	from frappe.utils.pdf import get_pdf

	frappe.has_permission("Accessory Record", "read", throw=True)
	frappe.has_permission("Accessory Quality Inspection", "read", throw=True)

	ctx = build_style_qc_report_context(production_order)
	body_html = frappe.render_template(
		"accessories_management/accessories_management/print_format/accessory_style_qc_a4/accessory_style_qc_a4.html",
		ctx,
	)
	style_tag = (ctx["header"].get("style_no") or ctx["header"].get("production_order") or "Report").replace("/", "-")
	full_html = (
		'<!DOCTYPE html><html><head><meta charset="utf-8">'
		f"<title>Accessory QC - {frappe.utils.escape_html(style_tag)}</title>"
		f"</head><body>{body_html}</body></html>"
	)
	pdf_bytes = get_pdf(
		full_html,
		options={
			"page-size": "A4",
			"orientation": "Portrait",
			"margin-top": "8mm",
			"margin-right": "8mm",
			"margin-bottom": "8mm",
			"margin-left": "8mm",
			"encoding": "UTF-8",
		},
	)
	frappe.local.response.filename = f"Accessory-QC-{style_tag}.pdf"
	frappe.local.response.filecontent = pdf_bytes
	frappe.local.response.type = "pdf"
