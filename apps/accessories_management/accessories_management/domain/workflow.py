"""Pure Python domain workflow rules for Accessories Management."""

from __future__ import annotations

from accessories_management.domain.constants import (
	DEFECTIVE_CABINET_LOCATION,
	LIFE_CLOSED,
	LIFE_IN_QC,
	LIFE_IN_STOCK,
	LIFE_ISSUED_OUT,
	LIFE_NOT_ARRIVED,
	LIFE_PARTIAL_ISSUED,
	LIFE_WAIT_CARD,
	LIFE_WAIT_PUTAWAY,
	LIFE_WAIT_QC,
	QC_APPROVED_STATUSES,
	QC_DRAFT,
	QC_WAIT_QA,
	ROLE_QA,
	ROLE_QC,
	ROLE_SUPERVISOR,
	ROLE_VIEWER,
	ROLE_WORKSHOP,
	TRIM_CONFIRMED,
)


def compute_receipt_variance(doc_qty: int | float | None, received_qty: int | float | None) -> dict:
	"""Compute receipt variance (received - doc) and status label."""
	doc_n = int(doc_qty or 0)
	rec_n = int(received_qty or 0)
	if doc_n < 0 or rec_n < 0:
		raise ValueError("单据数量与实收数量不能为负数")
	variance = rec_n - doc_n
	if rec_n == 0:
		status = "未到货"
	elif variance == 0:
		status = "齐数"
	elif variance < 0:
		status = "短缺"
	else:
		status = "超收"
	return {"variance_qty": variance, "variance_status": status}


def compute_stock_balance(
	received_qty: int | float | None,
	issued_qty: int | float | None,
	returned_qty: int | float | None,
) -> int:
	"""Return current warehouse stock balance."""
	return max(0, int(received_qty or 0) - int(issued_qty or 0) + int(returned_qty or 0))


def can_putaway_record(
	received_qty: int | float | None,
	qc_status: str | None,
	trim_card_status: str | None,
	is_closed: int | bool = 0,
) -> tuple[bool, str]:
	"""Validate whether an accessory record satisfies put-away prerequisites."""
	if int(is_closed or 0):
		return False, "该辅料记录已退回结案，不能入库"
	if int(received_qty or 0) <= 0:
		return False, "实收数量为 0（未到货），不能入库"
	if (qc_status or "") not in QC_APPROVED_STATUSES:
		return False, "必须先完成质检并达到【合格】或【特采放行】才能入库"
	if (trim_card_status or "") != TRIM_CONFIRMED:
		return False, "必须先完成辅料卡制作并经 QA 确认才能入库"
	return True, ""


def derive_lifecycle_status(
	received_qty: int | float | None,
	qc_status: str | None,
	trim_card_status: str | None,
	is_stocked: int | bool,
	issued_qty: int | float | None,
	returned_qty: int | float | None,
	is_closed: int | bool,
) -> str:
	"""Compute human-readable lifecycle status for an accessory record."""
	if int(is_closed or 0):
		return LIFE_CLOSED
	rec = int(received_qty or 0)
	if rec <= 0:
		return LIFE_NOT_ARRIVED
	qc = (qc_status or "").strip()
	if qc in ("", "未到货", "待检验"):
		return LIFE_WAIT_QC
	if qc in (QC_DRAFT, QC_WAIT_QA, "不合格"):
		return LIFE_IN_QC
	if (trim_card_status or "").strip() != TRIM_CONFIRMED:
		return LIFE_WAIT_CARD
	if not int(is_stocked or 0):
		return LIFE_WAIT_PUTAWAY

	iss = int(issued_qty or 0)
	ret = int(returned_qty or 0)
	bal = compute_stock_balance(rec, iss, ret)
	if bal <= 0 and iss > 0:
		return LIFE_ISSUED_OUT
	if iss > 0:
		return LIFE_PARTIAL_ISSUED
	return LIFE_IN_STOCK


def validate_issue_qty(issue_qty: int | float | None, available_qty: int | float | None) -> int:
	"""Validate issue quantity against live available stock."""
	try:
		qty = int(issue_qty)
	except (TypeError, ValueError) as exc:
		raise ValueError("出库数量必须为整数") from exc
	avail = int(available_qty or 0)
	if qty <= 0:
		raise ValueError("出库数量必须大于 0")
	if qty > avail:
		raise ValueError(f"出库数量 {qty} 不能大于当前可用库存 {avail}")
	return qty


def validate_return_qty(
	return_qty: int | float | None,
	issued_qty: int | float | None,
	already_returned_qty: int | float | None = 0,
) -> int:
	"""Validate return quantity (0 allowed, cannot exceed net unreturned issued qty)."""
	if return_qty in (None, ""):
		raise ValueError("请填写退回数量（无余料可填 0）")
	try:
		qty = int(return_qty)
	except (TypeError, ValueError) as exc:
		raise ValueError("退回数量必须为整数") from exc
	if qty < 0:
		raise ValueError("退回数量不能为负数")
	max_returnable = max(0, int(issued_qty or 0) - int(already_returned_qty or 0))
	if qty > max_returnable:
		raise ValueError(f"退回数量 {qty} 不能大于可退数量 {max_returnable}")
	return qty


def is_style_kit_complete(records: list[dict] | tuple[dict, ...], manual_kit_complete: bool = False) -> bool:
	"""Determine whether a Production Order's accessories are kit-complete.

	- Requires at least 1 active record.
	- When manual_kit_complete is False: EVERY record must have received_qty > 0,
	  qc_status in ('合格', '特采放行'), and trim_card_status == '已确认'.
	- When manual_kit_complete is True: requires >= 1 arrived record and all arrived
	  records must be QC-approved and Trim Card QA-confirmed.
	"""
	rows = [r for r in (records or ()) if r]
	if not rows:
		return False

	if manual_kit_complete:
		arrived = [r for r in rows if int(r.get("received_qty") or 0) > 0]
		if not arrived:
			return False
		return all(
			(r.get("qc_status") or "") in QC_APPROVED_STATUSES
			and (r.get("trim_card_status") or "") == TRIM_CONFIRMED
			for r in arrived
		)

	return all(
		int(r.get("received_qty") or 0) > 0
		and (r.get("qc_status") or "") in QC_APPROVED_STATUSES
		and (r.get("trim_card_status") or "") == TRIM_CONFIRMED
		for r in rows
	)


def po_requires_label_stage(route_process: str | None) -> bool:
	"""Return True if the Production Order's process route passes through 车唛 (label sewing).

	Matches the 8-department order: 织机 -> 查片 -> 缝挑 -> 洗水 -> 车唛 -> 烫衣 -> 查补 -> 包装.
	Orders starting at 查补/烫衣/包装 skip 车唛.
	"""
	text = (route_process or "").strip()
	if not text:
		return True
	for post_label_prefix in ("查补", "烫", "包"):
		if text.startswith(post_label_prefix):
			return False
	return True


def _role_set(roles) -> set[str]:
	return {str(r) for r in (roles or ()) if r}


def can_supervise(roles) -> bool:
	rset = _role_set(roles)
	return bool({"System Manager", "Administrator", ROLE_SUPERVISOR} & rset)


def can_qc(roles) -> bool:
	rset = _role_set(roles)
	return bool({"System Manager", "Administrator", ROLE_QC, ROLE_SUPERVISOR} & rset)


def can_qa(roles) -> bool:
	rset = _role_set(roles)
	return bool({"System Manager", "Administrator", ROLE_QA, ROLE_SUPERVISOR} & rset)


def can_workshop(roles) -> bool:
	rset = _role_set(roles)
	return bool({"System Manager", "Administrator", ROLE_WORKSHOP, ROLE_SUPERVISOR} & rset)


def can_view(roles) -> bool:
	rset = _role_set(roles)
	return bool(
		{"System Manager", "Administrator", ROLE_SUPERVISOR, ROLE_QC, ROLE_QA, ROLE_WORKSHOP, ROLE_VIEWER} & rset
	)


def is_defective_cabinet_location(location_code: str | None) -> bool:
	"""Return True if location_code refers to the unified defective cabinet."""
	return (location_code or "").strip() == DEFECTIVE_CABINET_LOCATION


def validate_defective_entry(defective_qty: int | float | None, storage_location: str | None = None) -> dict:
	"""Validate sporadic defective accessory entry and lock storage_location to the defective cabinet."""
	if defective_qty in (None, ""):
		raise ValueError("请填写不合格数量")
	try:
		qty = int(defective_qty)
	except (TypeError, ValueError) as exc:
		raise ValueError("不合格数量必须为整数") from exc
	if qty <= 0:
		raise ValueError("不合格数量必须大于 0")
	loc = (storage_location or "").strip()
	if loc and loc != DEFECTIVE_CABINET_LOCATION:
		raise ValueError(f"不合格辅料存放位置必须统一为【{DEFECTIVE_CABINET_LOCATION}】")
	return {"defective_qty": qty, "storage_location": DEFECTIVE_CABINET_LOCATION}


def evaluate_style_arrival_completeness(
	records: list[dict] | tuple[dict, ...],
	order_qty: int | float | None,
	manual_confirmed: bool = False,
) -> dict:
	"""Evaluate style-level and per-type arrival completeness.

	A style is marked ``已来齐`` ONLY when:
	1. Every active accessory type has ``received_qty > order_qty`` (strictly greater, with ``order_qty > 0``), AND
	2. An operator has manually confirmed ``manual_confirmed=True``.
	"""
	order_n = int(order_qty or 0)
	by_type: dict[str, dict] = {}
	for rec in records or ():
		if not rec or int(rec.get("is_closed") or 0):
			continue
		atype = (rec.get("accessory_type") or "").strip() or "未分类"
		bucket = by_type.setdefault(
			atype,
			{
				"accessory_type": atype,
				"received_qty": 0,
				"doc_qty": 0,
				"order_qty": order_n,
				"uom": rec.get("uom") or "PCS",
			},
		)
		bucket["received_qty"] += int(rec.get("received_qty") or 0)
		bucket["doc_qty"] += int(rec.get("doc_qty") or 0)

	arrived_complete_types = 0
	for bucket in by_type.values():
		exceeds = order_n > 0 and bucket["received_qty"] > order_n
		bucket["item_arrived_complete"] = exceeds
		bucket["arrival_label"] = "已来齐" if exceeds else "未齐"
		if exceeds:
			arrived_complete_types += 1

	total_types = len(by_type)
	all_types_exceed_order = total_types > 0 and arrived_complete_types == total_types
	is_arrived_complete = bool(all_types_exceed_order and manual_confirmed)
	return {
		"order_qty": order_n,
		"total_types": total_types,
		"arrived_complete_types": arrived_complete_types,
		"all_types_exceed_order": all_types_exceed_order,
		"manual_confirmed": bool(manual_confirmed),
		"is_arrived_complete": is_arrived_complete,
		"arrival_label": "已来齐" if is_arrived_complete else "未齐",
		"by_type": by_type,
	}


def derive_style_lifecycle_status(records: list[dict] | tuple[dict, ...]) -> str:
	"""Derive aggregate lifecycle status across a style's accessory records."""
	rows = [r for r in (records or ()) if r]
	if not rows:
		return LIFE_NOT_ARRIVED
	active = [r for r in rows if not int(r.get("is_closed") or 0)]
	if not active:
		return LIFE_CLOSED

	statuses = [
		derive_lifecycle_status(
			r.get("received_qty"),
			r.get("qc_status"),
			r.get("trim_card_status"),
			r.get("is_stocked"),
			r.get("issued_qty"),
			r.get("returned_qty"),
			r.get("is_closed"),
		)
		for r in active
	]
	qc_vals = {(r.get("qc_status") or "").strip() for r in active}
	has_waiting_qc = any(q in ("", "未到货", "待检验", QC_DRAFT, QC_WAIT_QA, "不合格") for q in qc_vals)
	has_started_qc = any(q in (QC_DRAFT, QC_WAIT_QA, "不合格", *QC_APPROVED_STATUSES) for q in qc_vals)

	if LIFE_IN_QC in statuses or (has_waiting_qc and has_started_qc):
		return LIFE_IN_QC
	if all(s == LIFE_NOT_ARRIVED for s in statuses):
		return LIFE_NOT_ARRIVED
	if LIFE_WAIT_QC in statuses:
		return LIFE_WAIT_QC
	if LIFE_WAIT_CARD in statuses:
		return LIFE_WAIT_CARD
	if LIFE_WAIT_PUTAWAY in statuses:
		return LIFE_WAIT_PUTAWAY
	if LIFE_PARTIAL_ISSUED in statuses or (
		any(s == LIFE_ISSUED_OUT for s in statuses) and any(s == LIFE_IN_STOCK for s in statuses)
	):
		return LIFE_PARTIAL_ISSUED
	if all(s == LIFE_ISSUED_OUT for s in statuses):
		return LIFE_ISSUED_OUT
	return LIFE_IN_STOCK
