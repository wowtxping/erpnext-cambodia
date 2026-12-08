"""Repair rows moved by the old name-swap version of the pressing/mending patch."""

from __future__ import annotations

import frappe

from completion.patches.v1_0.swap_pressing_mending import _stage_rows, normalize_order_rows


def execute() -> None:
	for name in frappe.get_all(
		"Completion Order",
		filters={"overall_status": ["!=", "已完成"]},
		pluck="name",
	):
		normalize_order_rows(_stage_rows(name))
