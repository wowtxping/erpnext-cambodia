"""Shared helpers for Production Order snapshots, fiber standards lookup, and safe image Base64 embedding."""

from __future__ import annotations

import base64
import json
import mimetypes
import os
import re

import frappe
from frappe import _

from yarn_management.domain.standards import compute_blend_standards, default_fiber_standards_map

_SAFE_DATA_URI_RE = re.compile(r"^data:image/(?i:png|jpeg|jpg|webp|gif);base64,[A-Za-z0-9+/=\s]+$")


def fetch_po_snapshot(production_order: str) -> dict:
	if not production_order:
		frappe.throw(_("请选择生产单 / Please select a Production Order"))
	po = frappe.db.get_value(
		"Production Order",
		production_order,
		["name", "factory", "customer", "style_no", "process", "qty", "delivery_date", "is_completed"],
		as_dict=True,
	)
	if not po:
		frappe.throw(_("未找到生产单: {0}").format(production_order))
	return {
		"production_order": po["name"],
		"factory": po.get("factory") or "",
		"customer": po.get("customer") or "",
		"style_no": po.get("style_no") or "",
		"route_process": po.get("process") or "",
		"order_qty": int(po.get("qty") or 0),
		"delivery_date": str(po["delivery_date"]) if po.get("delivery_date") else None,
		"is_completed": int(po.get("is_completed") or 0),
	}


def get_shared_yarn_records(production_order: str, filters: dict, fields: list[str]) -> list[dict]:
	"""多款共用 yarn records of the PO's customer, so a shared batch can be issued to / returned from any style."""
	customer = frappe.db.get_value("Production Order", production_order, "customer")
	if not customer:
		return []
	return frappe.get_all(
		"Yarn Record",
		filters={**filters, "is_shared": 1, "customer": customer},
		fields=[*fields, "is_shared", "shared_styles"],
		order_by="creation asc",
		limit_page_length=200,
	)


def get_active_fiber_standards_map() -> dict[str, dict]:
	std_map = default_fiber_standards_map()
	if frappe.db.exists("DocType", "Yarn Fiber Standard"):
		rows = frappe.get_all(
			"Yarn Fiber Standard",
			filters={"is_active": 1},
			fields=[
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
			],
			limit_page_length=200,
		)
		for row in rows:
			std_map[row["fiber_name"]] = row
	return std_map


def compute_composition_standards_from_db(
	composition_json: str | None,
	fallback_summary: str = "",
	fiber_standards_map: dict[str, dict] | None = None,
) -> dict:
	raw = (composition_json or "").strip()
	if not raw:
		if fallback_summary:
			return {
				"composition_text": fallback_summary,
				"standard_regain_pct": 0.0,
				"standard_moisture_pct": 0.0,
				"regain_tolerance_pct": 1.5,
				"shrinkage_len_min": -5.0,
				"shrinkage_len_max": 3.0,
				"shrinkage_wid_min": -5.0,
				"shrinkage_wid_max": 3.0,
				"count_tolerance_pct": 3.5,
			}
		return {}
	items = json.loads(raw)
	if not items:
		return {}
	std_map = fiber_standards_map if fiber_standards_map is not None else get_active_fiber_standards_map()
	return compute_blend_standards(items, std_map)


def file_url_to_data_uri(file_url: str | None) -> str:
	url = (file_url or "").strip()
	if not url:
		return ""
	if url.startswith("data:"):
		return url if _SAFE_DATA_URI_RE.match(url) else ""

	if url.startswith("/private/files/"):
		clean_url = url.split("?", 1)[0]
		file_rows = frappe.get_all("File", filters={"file_url": clean_url}, fields=["name"], limit=1)
		if not file_rows:
			return ""
		file_name = file_rows[0]["name"] if isinstance(file_rows[0], dict) else getattr(file_rows[0], "name", None)
		if not file_name or not frappe.get_doc("File", file_name).has_permission("read"):
			return ""
		base_dir = os.path.realpath(frappe.get_site_path("private", "files"))
		rel = clean_url[len("/private/files/") :]
	elif url.startswith("/files/"):
		base_dir = os.path.realpath(frappe.get_site_path("public", "files"))
		rel = url[len("/files/") :]
	else:
		return ""

	rel = rel.split("?", 1)[0].lstrip("/\\")
	full_path = os.path.realpath(os.path.join(base_dir, rel))
	if not (full_path == base_dir or full_path.startswith(base_dir + os.sep)):
		return ""
	if not os.path.isfile(full_path):
		return ""

	mime, _unused = mimetypes.guess_type(full_path)
	if not mime or not mime.startswith("image/"):
		return ""
	with open(full_path, "rb") as f:
		b64 = base64.b64encode(f.read()).decode("ascii")
	return f"data:{mime};base64,{b64}"
