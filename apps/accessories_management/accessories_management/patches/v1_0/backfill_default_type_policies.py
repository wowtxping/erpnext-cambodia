"""Backfill default size-split and shared policies on existing Accessory Types."""

from __future__ import annotations

import frappe

from accessories_management.domain.constants import DEFAULT_TYPE_POLICIES


def should_backfill_policy(current_policy: str | None, current_shared: int | bool | None) -> bool:
	"""Return True when a row still holds the untouched schema default."""
	return (current_policy or "").strip() in ("", "不分码") and not int(current_shared or 0)


def execute() -> None:
	if not frappe.db.exists("DocType", "Accessory Type"):
		return
	for type_code, (policy, is_shared) in DEFAULT_TYPE_POLICIES.items():
		row = frappe.db.get_value(
			"Accessory Type",
			{"type_code": type_code},
			["name", "size_split_policy", "is_shared"],
			as_dict=True,
		)
		if not row:
			continue
		if not should_backfill_policy(row.get("size_split_policy"), row.get("is_shared")):
			continue
		frappe.db.set_value(
			"Accessory Type",
			row["name"],
			{"size_split_policy": policy, "is_shared": is_shared},
			update_modified=False,
		)
