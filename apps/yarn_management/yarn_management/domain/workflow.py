"""Pure Python workflow rules for Yarn Management."""

from __future__ import annotations

from yarn_management.domain.constants import (
	DEFECTIVE_YARN_LOCATION,
	LIFE_CLOSED,
	LIFE_IN_QC,
	LIFE_IN_STOCK,
	LIFE_ISSUED_OUT,
	LIFE_NOT_ARRIVED,
	LIFE_PARTIAL_ISSUED,
	LIFE_WAIT_PUTAWAY,
	LIFE_WAIT_QC,
	QC_APPROVED_STATUSES,
	QC_DRAFT,
	QC_WAIT_QA,
	ROLE_YARN_QA,
	ROLE_YARN_QC,
	ROLE_YARN_SUPERVISOR,
	ROLE_YARN_VIEWER,
	ROLE_YARN_WORKSHOP,
)


def compute_yarn_receipt_variance(
	doc_bags: int | float | None,
	doc_weight_kg: float | None,
	received_bags: int | float | None,
	received_weight_kg: float | None,
) -> dict:
	db = int(doc_bags or 0)
	dw = round(float(doc_weight_kg or 0.0), 2)
	rb = int(received_bags or 0)
	rw = round(float(received_weight_kg or 0.0), 2)
	if db < 0 or dw < 0 or rb < 0 or rw < 0:
		raise ValueError("包数与重量不能为负数")

	bags_var = rb - db
	weight_var = round(rw - dw, 2)
	if rw <= 0 and rb <= 0:
		status = "未到货"
	elif abs(weight_var) <= 0.01:
		status = "齐重"
	elif weight_var < 0:
		status = "短重"
	else:
		status = "超重"
	return {
		"bags_variance": bags_var,
		"weight_variance_kg": weight_var,
		"variance_status": status,
	}


def compute_yarn_stock_balance(
	received_bags: int | float | None,
	issued_bags: int | float | None,
	returned_bags: int | float | None,
	received_weight_kg: float | None,
	issued_weight_kg: float | None,
	returned_weight_kg: float | None,
) -> dict:
	bags_bal = max(0, int(received_bags or 0) - int(issued_bags or 0) + int(returned_bags or 0))
	weight_bal = round(
		max(0.0, float(received_weight_kg or 0.0) - float(issued_weight_kg or 0.0) + float(returned_weight_kg or 0.0)),
		2,
	)
	return {"current_stock_bags": bags_bal, "current_stock_weight_kg": weight_bal}


def is_defective_yarn_location(location_code: str | None) -> bool:
	return (location_code or "").strip() == DEFECTIVE_YARN_LOCATION


def can_putaway_yarn(
	received_weight_kg: float | None,
	qc_status: str | None,
	is_closed: int | bool = 0,
) -> tuple[bool, str]:
	if int(is_closed or 0):
		return False, "该纱线记录已退回结案，不能入库"
	if float(received_weight_kg or 0.0) <= 0:
		return False, "实收重量为 0（未到货），不能入库"
	if (qc_status or "") not in QC_APPROVED_STATUSES:
		return False, "必须先完成纱线质检并达到【合格】或【特采放行】才能入库"
	return True, ""


def derive_yarn_lifecycle_status(
	received_weight_kg: float | None,
	qc_status: str | None,
	is_stocked: int | bool,
	issued_weight_kg: float | None,
	returned_weight_kg: float | None,
	is_closed: int | bool,
) -> str:
	if int(is_closed or 0):
		return LIFE_CLOSED
	rw = float(received_weight_kg or 0.0)
	if rw <= 0:
		return LIFE_NOT_ARRIVED
	qc = (qc_status or "").strip()
	if qc in ("", "未到货", "待检验"):
		return LIFE_WAIT_QC
	if qc in (QC_DRAFT, QC_WAIT_QA, "不合格"):
		return LIFE_IN_QC
	if not int(is_stocked or 0):
		return LIFE_WAIT_PUTAWAY

	iw = float(issued_weight_kg or 0.0)
	retw = float(returned_weight_kg or 0.0)
	bal = round(max(0.0, rw - iw + retw), 2)
	if bal <= 0.0 and iw > 0:
		return LIFE_ISSUED_OUT
	if iw > 0:
		return LIFE_PARTIAL_ISSUED
	return LIFE_IN_STOCK


def detect_multi_dye_lots(records: list[dict] | tuple[dict, ...]) -> set[tuple[str, str]]:
	"""Return (production_order, color_name) pairs that have >= 2 distinct dye lots."""
	lots_by_key: dict[tuple[str, str], set[str]] = {}
	raw_keys_by_norm: dict[tuple[str, str], set[tuple[str, str]]] = {}
	for rec in records or ():
		if int(rec.get("is_closed") or 0):
			continue
		po = (rec.get("production_order") or "").strip()
		color = (rec.get("color_name") or "").strip()
		lot = (rec.get("dye_lot") or "").strip()
		if not po or not color or not lot:
			continue
		norm_key = (po, color.casefold())
		lots_by_key.setdefault(norm_key, set()).add(lot.casefold())
		raw_keys_by_norm.setdefault(norm_key, set()).add((po, color))
	return {
		raw_key
		for norm_key, lots in lots_by_key.items()
		if len(lots) >= 2
		for raw_key in raw_keys_by_norm[norm_key]
	}


def validate_yarn_issue(
	issue_weight_kg: float | None,
	available_weight_kg: float | None,
	issue_bags: int | float | None = 0,
	available_bags: int | float | None = 0,
) -> dict:
	try:
		w = round(float(issue_weight_kg or 0.0), 2)
	except (TypeError, ValueError) as exc:
		raise ValueError("出库重量必须为数字") from exc
	avail_w = round(float(available_weight_kg or 0.0), 2)
	if w <= 0:
		raise ValueError("出库重量必须大于 0 KG")
	if w > avail_w + 1e-6:
		raise ValueError(f"出库重量 {w} KG 不能大于当前可用库存 {avail_w} KG")

	try:
		b = int(issue_bags or 0)
	except (TypeError, ValueError) as exc:
		raise ValueError("出库包数必须为整数") from exc
	avail_b = int(available_bags or 0)
	if b < 0:
		raise ValueError("出库包数不能为负数")
	if b > avail_b:
		raise ValueError(f"出库包数 {b} 不能大于当前可用包数 {avail_b}")
	return {"issue_weight_kg": w, "issue_bags": b}


def validate_yarn_return(
	return_weight_kg: float | None,
	issued_weight_kg: float | None,
	already_returned_weight_kg: float | None = 0.0,
	return_bags: int | float | None = 0,
	issued_bags: int | float | None = 0,
	already_returned_bags: int | float | None = 0,
) -> dict:
	if return_weight_kg in (None, ""):
		raise ValueError("请填写退回重量（无余纱可填 0）")
	try:
		w = round(float(return_weight_kg), 2)
	except (TypeError, ValueError) as exc:
		raise ValueError("退回重量必须为数字") from exc
	if w < 0:
		raise ValueError("退回重量不能为负数")
	max_w = round(max(0.0, float(issued_weight_kg or 0.0) - float(already_returned_weight_kg or 0.0)), 2)
	if w > max_w + 1e-6:
		raise ValueError(f"退回重量 {w} KG 不能大于可退重量 {max_w} KG")

	try:
		b = int(return_bags or 0)
	except (TypeError, ValueError) as exc:
		raise ValueError("退回包数必须为整数") from exc
	if b < 0:
		raise ValueError("退回包数不能为负数")
	max_b = max(0, int(issued_bags or 0) - int(already_returned_bags or 0))
	if b > max_b:
		raise ValueError(f"退回包数 {b} 不能大于可退包数 {max_b}")
	return {"return_weight_kg": w, "return_bags": b}


def is_po_yarn_complete(records: list[dict] | tuple[dict, ...], manual_complete: bool = False) -> bool:
	rows = [r for r in (records or ()) if r]
	if not rows:
		return False
	if manual_complete:
		arrived = [r for r in rows if float(r.get("received_weight_kg") or 0.0) > 0]
		if not arrived:
			return False
		return all((r.get("qc_status") or "") in QC_APPROVED_STATUSES for r in arrived)
	return all(
		float(r.get("received_weight_kg") or 0.0) > 0 and (r.get("qc_status") or "") in QC_APPROVED_STATUSES
		for r in rows
	)


def _role_set(roles) -> set[str]:
	return {str(r) for r in (roles or ()) if r}


def can_yarn_supervise(roles) -> bool:
	return bool({"System Manager", "Administrator", ROLE_YARN_SUPERVISOR} & _role_set(roles))


def can_yarn_qc(roles) -> bool:
	return bool({"System Manager", "Administrator", ROLE_YARN_QC, ROLE_YARN_SUPERVISOR} & _role_set(roles))


def can_yarn_qa(roles) -> bool:
	return bool({"System Manager", "Administrator", ROLE_YARN_QA, "Quality Manager", ROLE_YARN_SUPERVISOR} & _role_set(roles))


def can_yarn_workshop(roles) -> bool:
	return bool({"System Manager", "Administrator", ROLE_YARN_WORKSHOP, ROLE_YARN_SUPERVISOR} & _role_set(roles))


def can_yarn_view(roles) -> bool:
	return bool(
		{"System Manager", "Administrator", ROLE_YARN_SUPERVISOR, ROLE_YARN_QC, ROLE_YARN_QA, ROLE_YARN_WORKSHOP, ROLE_YARN_VIEWER}
		& _role_set(roles)
	)


def yarn_record_belongs_to(rec: dict, production_order: str, customer: str | None) -> bool:
	"""A record may go on a PO's issue/return when it is that PO's, or 多款共用 for the same customer."""
	if (rec.get("production_order") or "") == (production_order or ""):
		return True
	return bool(int(rec.get("is_shared") or 0)) and bool(customer) and (rec.get("customer") or "") == customer
