"""Sync factory 204-bin shelf locations and retire legacy 32 sample codes."""

from __future__ import annotations

import frappe

from accessories_management.domain.constants import (
	DEFAULT_DEFECTIVE_CABINET,
	DEFAULT_SHELF_LOCATIONS,
	LEGACY_SAMPLE_SHELF_CODES,
)


def is_shelf_referenced(location_code: str) -> bool:
	"""Return True if any Accessory Record or Accessory Return Item references the shelf code."""
	for doctype in ("Accessory Record", "Accessory Return Item"):
		if frappe.db.exists("DocType", doctype) and frappe.db.exists(
			doctype, {"shelf_location": location_code}
		):
			return True
	return False


def execute() -> None:
	"""Upsert the 204 factory shelf bins and delete or deactivate legacy sample codes."""
	if not frappe.db.exists("DocType", "Accessory Shelf Location"):
		return

	defective_code = DEFAULT_DEFECTIVE_CABINET["location_code"]
	for item in (*DEFAULT_SHELF_LOCATIONS, DEFAULT_DEFECTIVE_CABINET):
		code = item["location_code"]
		if not frappe.db.exists("Accessory Shelf Location", code):
			frappe.get_doc(
				{
					"doctype": "Accessory Shelf Location",
					**item,
					"is_active": 1,
				}
			).insert(ignore_permissions=True)
		elif code != defective_code:
			frappe.db.set_value(
				"Accessory Shelf Location",
				code,
				{
					"zone": item["zone"],
					"rack": item["rack"],
					"shelf_level": item["shelf_level"],
					"row_index": item["row_index"],
					"col_index": item["col_index"],
					"display_label": item["display_label"],
					"capacity_note": item["capacity_note"],
					"is_active": 1,
				},
				update_modified=False,
			)

	for legacy_code in LEGACY_SAMPLE_SHELF_CODES:
		if not frappe.db.exists("Accessory Shelf Location", legacy_code):
			continue
		if is_shelf_referenced(legacy_code):
			frappe.db.set_value(
				"Accessory Shelf Location",
				legacy_code,
				"is_active",
				0,
				update_modified=False,
			)
		else:
			frappe.delete_doc("Accessory Shelf Location", legacy_code, ignore_permissions=True, force=True)
