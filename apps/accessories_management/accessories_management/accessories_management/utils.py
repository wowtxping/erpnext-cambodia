"""Shared helpers for Production Order snapshots and safe image Base64 embedding."""

from __future__ import annotations

import base64
import mimetypes
import os
import re

import frappe
from frappe import _

_SAFE_DATA_IMAGE_RE = re.compile(
	r"^data:image/(?i:png|jpeg|jpg|webp|gif);base64,[A-Za-z0-9+/=\s]+$"
)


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


def file_url_to_data_uri(file_url: str | None) -> str:
	url = (file_url or "").strip()
	if not url:
		return ""
	if url.startswith("data:"):
		return url if _SAFE_DATA_IMAGE_RE.fullmatch(url) else ""

	if url.startswith("/private/files/"):
		clean_url = url.split("?", 1)[0]
		files = frappe.get_all(
			"File",
			filters={"file_url": clean_url},
			fields=["name"],
			limit=1,
		)
		if not files:
			return ""
		if not frappe.get_doc("File", files[0]["name"]).has_permission("read"):
			return ""
		base_dir = os.path.realpath(frappe.get_site_path("private", "files"))
		rel = clean_url[len("/private/files/") :]
	elif url.startswith("/files/"):
		clean_url = url.split("?", 1)[0]
		base_dir = os.path.realpath(frappe.get_site_path("public", "files"))
		rel = clean_url[len("/files/") :]
	else:
		return ""

	rel = rel.lstrip("/\\")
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
