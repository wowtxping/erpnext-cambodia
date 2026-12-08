"""Enable 多款共用 (shared across styles) for 主唛/主标, 产地唛, 尺码唛/尺码标, 特殊唛 and 纽扣.

Matches by type_code first, then by type name, so sites whose types were renamed
(e.g. 主标 / 尺码标) are covered too. Only flips is_shared from 0 to 1.
"""

from __future__ import annotations

import frappe

from accessories_management.domain.constants import SHARED_LABEL_TYPE_CODES

SHARED_LABEL_TYPE_NAMES = ("主唛", "主标", "产地唛", "尺码唛", "尺码标", "特殊唛", "纽扣")


def target_type_names() -> list[str]:
	names: list[str] = []
	for type_code in SHARED_LABEL_TYPE_CODES:
		name = frappe.db.get_value("Accessory Type", {"type_code": type_code}, "name")
		if name and name not in names:
			names.append(name)
	for type_name in SHARED_LABEL_TYPE_NAMES:
		if type_name not in names and frappe.db.exists("Accessory Type", type_name):
			names.append(type_name)
	return names


def execute() -> None:
	if not frappe.db.exists("DocType", "Accessory Type"):
		return
	for name in target_type_names():
		if int(frappe.db.get_value("Accessory Type", name, "is_shared") or 0) == 1:
			continue
		frappe.db.set_value("Accessory Type", name, "is_shared", 1, update_modified=False)
