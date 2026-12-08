"""Pure Python rules for 补纱申请 (Yarn Top-up Request).

Flow: 业务跟单 picks an existing 纱线出库单, its yarn lines load, they pick a
分缸号 (an in-stock Yarn Record of the same yarn) + 补纱重量 per line and sign
→ 生产经理 signs = 补纱发出: stock of the picked records is deducted, status 在途
→ 收货人 signs → 已签收.
"""

from __future__ import annotations

from yarn_management.domain.constants import (
	ROLE_PRODUCTION_MANAGER,
	ROLE_YARN_MERCHANDISER,
	ROLE_YARN_SUPERVISOR,
	ROLE_YARN_WORKSHOP,
	TOPUP_CANCELLED,
	TOPUP_DONE,
	TOPUP_DRAFT,
	TOPUP_WAIT_MANAGER,
	TOPUP_WAIT_RECEIVE,
)

_ADMIN = {"System Manager", "Administrator"}

# step name -> (status required before, status after, roles allowed)
TOPUP_STEPS = {
	"request": (TOPUP_DRAFT, TOPUP_WAIT_MANAGER, frozenset(_ADMIN | {ROLE_YARN_MERCHANDISER, ROLE_YARN_SUPERVISOR})),
	"approve": (TOPUP_WAIT_MANAGER, TOPUP_WAIT_RECEIVE, frozenset(_ADMIN | {ROLE_PRODUCTION_MANAGER})),
	"receive": (TOPUP_WAIT_RECEIVE, TOPUP_DONE, frozenset(_ADMIN | {ROLE_YARN_WORKSHOP, ROLE_YARN_SUPERVISOR})),
}

TOPUP_STEP_ROLE_LABEL = {
	"request": "业务跟单",
	"approve": "生产经理",
	"receive": "收货人（车间领纱 / 纱线仓库主管）",
}

# Who may cancel an unfinished request.
TOPUP_CANCEL_ROLES = frozenset(_ADMIN | {ROLE_YARN_MERCHANDISER, ROLE_YARN_SUPERVISOR, ROLE_PRODUCTION_MANAGER})


def _role_set(roles) -> set[str]:
	return {str(r) for r in (roles or [])}


def can_topup_step(step: str, roles) -> bool:
	if step not in TOPUP_STEPS:
		raise ValueError(f"未知步骤: {step}")
	return bool(TOPUP_STEPS[step][2] & _role_set(roles))


def can_topup_cancel(roles) -> bool:
	return bool(TOPUP_CANCEL_ROLES & _role_set(roles))


def next_topup_status(step: str, current_status: str | None) -> str:
	"""Return the status after ``step``; raise ValueError if the step is not allowed now."""
	if step not in TOPUP_STEPS:
		raise ValueError(f"未知步骤: {step}")
	before, after, _roles = TOPUP_STEPS[step]
	current = current_status or TOPUP_DRAFT
	if current != before:
		raise ValueError(f"当前状态为【{current}】，不能执行此签字（需要【{before}】）")
	return after


def is_topup_locked(status: str | None) -> bool:
	"""After 业务跟单 signs, the lines can no longer be edited."""
	return (status or TOPUP_DRAFT) != TOPUP_DRAFT


def can_cancel_status(status: str | None) -> bool:
	"""Only before 补纱发出 (stock is deducted when 生产经理 signs)."""
	return (status or TOPUP_DRAFT) in (TOPUP_DRAFT, TOPUP_WAIT_MANAGER)


def _to_weight(val) -> float:
	try:
		w = round(float(val or 0), 2)
	except (TypeError, ValueError):
		raise ValueError("补纱重量必须是数字")
	if w < 0:
		raise ValueError("补纱重量不能为负数")
	return w


def normalize_topup_lines(lines: list[dict]) -> list[dict]:
	"""Clean the lines filled by 业务跟单 before signing.

	- rows with neither 分缸号 nor 补纱重量 are dropped (yarn not needed);
	- a row with 补纱重量 needs a 分缸号 (``topup_yarn_record``, an in-stock record) and vice versa;
	- the same yarn + 分缸号 may only appear once;
	- at least one row must ask for yarn.
	"""
	cleaned: list[dict] = []
	seen: set[tuple[str, str]] = set()
	for idx, raw in enumerate(lines or [], start=1):
		row = dict(raw or {})
		stock_rec = str(row.get("topup_yarn_record") or "").strip()
		lot = str(row.get("topup_dye_lot") or "").strip()
		weight = _to_weight(row.get("topup_weight_kg"))
		label = " · ".join(
			p for p in (str(row.get("composition_summary") or "").strip(), str(row.get("color_name") or "").strip()) if p
		) or f"第 {idx} 行"
		if not stock_rec and weight <= 0:
			continue
		if not stock_rec:
			raise ValueError(f"{label}：填写了补纱重量，请选分缸号")
		if weight <= 0:
			raise ValueError(f"{label}：选了分缸号 {lot or stock_rec}，请填补纱重量")
		key = (str(row.get("yarn_record") or row.get("source_issue_item") or idx), stock_rec)
		if key in seen:
			raise ValueError(f"{label}：分缸号 {lot or stock_rec} 重复，请合并成一行")
		seen.add(key)
		row["topup_yarn_record"] = stock_rec
		row["topup_dye_lot"] = lot
		row["topup_weight_kg"] = weight
		cleaned.append(row)
	if not cleaned:
		raise ValueError("请至少填写一行的分缸号和补纱重量")
	return cleaned


def sum_by_stock_record(lines: list[dict]) -> dict[str, float]:
	"""Total 补纱重量 per stock record (two lines may draw from the same 缸)."""
	out: dict[str, float] = {}
	for r in lines or []:
		rec = str(r.get("topup_yarn_record") or "").strip()
		if rec:
			out[rec] = round(out.get(rec, 0.0) + _to_weight(r.get("topup_weight_kg")), 2)
	return out


def check_topup_stock(lines: list[dict], stock_by_record: dict[str, float], labels: dict[str, str] | None = None) -> dict[str, float]:
	"""Raise ValueError when a 缸 doesn't have enough stock; return the per-record deduction."""
	need = sum_by_stock_record(lines)
	for rec, w in need.items():
		avail = round(float(stock_by_record.get(rec) or 0.0), 2)
		if w > avail + 1e-6:
			name = (labels or {}).get(rec) or rec
			raise ValueError(f"分缸号 {name} 库存只有 {avail:.2f} KG，补纱要 {w:.2f} KG")
	return need


def total_topup_weight(lines: list[dict]) -> float:
	return round(sum(_to_weight(r.get("topup_weight_kg")) for r in (lines or [])), 2)


# ---------------------------------------------------------------------------
# 分缸号 must be the same yarn as the 原出库明细 snapshot: 成分 + 颜色 + 纱支/规格.
# The JS candidate filter (lotsFor / ytuKey in yarn_top_up_request.js) uses the
# same normalisation, so what the dropdown offers is what the server accepts.
# ---------------------------------------------------------------------------

_FULLWIDTH = str.maketrans({"／": "/", "　": " ", "＊": "*", "×": "*"})


def spec_key(val) -> str:
	"""Normalise one spec field for comparison: trim, collapse spaces, full-width → ASCII, casefold."""
	s = str(val or "").translate(_FULLWIDTH)
	return " ".join(s.split()).casefold()


def topup_spec_problem(source: dict, lot: dict) -> str | None:
	"""Why ``lot`` (a Yarn Record) can't top up the 原出库明细 ``source``; None if it can.

	Old issue lines / records without 纱支 are never matched by default — a person has to check them.
	"""
	if not spec_key(source.get("yarn_count")):
		return "原出库明细没有纱支/规格，不能自动匹配分缸号，请人工核对"
	if not spec_key(lot.get("yarn_count")):
		return "分缸号的纱线记录没有纱支/规格，请人工核对"
	for f, label in (("composition_summary", "成分"), ("color_name", "颜色"), ("yarn_count", "纱支/规格")):
		if spec_key(source.get(f)) != spec_key(lot.get(f)):
			return f"{label}不一致（原 {source.get(f) or '-'}，分缸 {lot.get(f) or '-'}）"
	return None


def is_same_topup_yarn(source: dict, lot: dict) -> bool:
	return topup_spec_problem(source, lot) is None


def check_topup_lots(
	lines: list[dict],
	recs: dict[str, dict],
	production_order: str,
	customer: str | None,
	approved_qc_statuses,
	belongs_to,
) -> dict[str, float]:
	"""Validate EVERY line against the (locked) stock records before anything is deducted.

	Checks per line: record exists, belongs to the PO (or 多款共用 same customer), same spec as the
	原出库明细 snapshot, in stock / QC passed / not closed; then the summed weight per 缸 against stock.
	Returns the per-record deduction; raises ValueError (nothing deducted) on the first problem.
	"""
	for idx, row in enumerate(lines or [], start=1):
		name = str(row.get("topup_yarn_record") or "").strip()
		if not name:
			raise ValueError("每一行都要选分缸号")
		rec = recs.get(name)
		if not rec:
			raise ValueError(f"第 {idx} 行分缸号的纱线记录 {name} 不存在")
		lot = rec.get("dye_lot") or name
		if not belongs_to(rec, production_order, customer):
			raise ValueError(f"第 {idx} 行分缸号 {lot} 不属于生产单 {production_order}")
		problem = topup_spec_problem(row, rec)
		if problem:
			raise ValueError(f"第 {idx} 行分缸号 {lot}：{problem}")
		if (
			not int(rec.get("is_stocked") or 0)
			or rec.get("qc_status") not in approved_qc_statuses
			or int(rec.get("is_closed") or 0)
		):
			raise ValueError(f"分缸号 {lot}（{name}）当前不可出库（未入库 / 质检未通过 / 已结案）")
	return check_topup_stock(
		lines,
		{n: r.get("current_stock_weight_kg") for n, r in recs.items()},
		{n: r.get("dye_lot") for n, r in recs.items()},
	)
