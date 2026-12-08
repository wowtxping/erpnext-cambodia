"""Enable optional size-split policy for labels, hangtags, and stickers."""

from __future__ import annotations

import frappe

from accessories_management.domain.constants import OPTIONAL_SIZE_SPLIT_TYPE_CODES


def should_enable_optional_size_split(current_policy: str | None) -> bool:
	"""Return True when size_split_policy is still empty or '不分码'."""
	return (current_policy or "").strip() in ("", "不分码")


def execute() -> None:
	if not frappe.db.exists("DocType", "Accessory Type"):
		return
	for type_code in OPTIONAL_SIZE_SPLIT_TYPE_CODES:
		row = frappe.db.get_value(
			"Accessory Type",
			{"type_code": type_code},
			["name", "size_split_policy"],
			as_dict=True,
		)
		if not row:
			continue
		if not should_enable_optional_size_split(row.get("size_split_policy")):
			continue
		frappe.db.set_value(
			"Accessory Type",
			row["name"],
			{"size_split_policy": "可选分码"},
			update_modified=False,
		)
