"""Swap 烫衣/查补 order for open Completion Orders created before the route change.

The swap changes only the two rows' order fields. Department values stay on their
own rows so any draft data remains attached to the correct department.
"""

from __future__ import annotations

import frappe

WAITING = "待前序"
CHANBU = "查补"
TANGYI = "烫衣"


def _stage_rows(order_name: str) -> list[dict]:
	return frappe.get_all(
		"Completion Order Stage",
		filters={
			"parent": order_name,
			"parenttype": "Completion Order",
			"parentfield": "stages",
			"department": ["in", [CHANBU, TANGYI]],
		},
		fields=["name", "department", "department_order", "idx", "stage_status"],
	)


def normalize_order_rows(rows: list[dict]) -> bool:
	"""Move 烫衣 before 查补 when an untouched order still has the old order.

	Returns True when the two rows were changed. The guard makes this safe to
	run repeatedly: an order already in the new order is left alone.
	"""
	by_dept = {row["department"]: row for row in rows}
	if set(by_dept) != {CHANBU, TANGYI}:
		return False

	chanbu = by_dept[CHANBU]
	tangyi = by_dept[TANGYI]
	if chanbu["stage_status"] != WAITING or tangyi["stage_status"] != WAITING:
		return False

	chanbu_order = int(chanbu["department_order"] or 0)
	tangyi_order = int(tangyi["department_order"] or 0)
	if chanbu_order != 6 or tangyi_order != 7:
		return False

	chanbu_idx = chanbu["idx"]
	tangyi_idx = tangyi["idx"]
	chanbu_update = {"department_order": tangyi_order}
	tangyi_update = {"department_order": chanbu_order}
	if chanbu_idx and tangyi_idx:
		chanbu_update["idx"] = tangyi_idx
		tangyi_update["idx"] = chanbu_idx

	frappe.db.set_value("Completion Order Stage", chanbu["name"], chanbu_update, update_modified=False)
	frappe.db.set_value("Completion Order Stage", tangyi["name"], tangyi_update, update_modified=False)
	return True


def execute() -> None:
	for name in frappe.get_all(
		"Completion Order",
		filters={"overall_status": ["!=", "已完成"]},
		pluck="name",
	):
		normalize_order_rows(_stage_rows(name))
