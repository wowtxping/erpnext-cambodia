"""Size-run and shared-allocation helpers for accessories receiving."""

from __future__ import annotations


def size_total(rows) -> int:
	"""Sum the qty column of child rows shaped like Accessory Size Qty."""
	return sum(max(0, int((row.get("qty") if isinstance(row, dict) else row.qty) or 0)) for row in (rows or []))


def allocate_evenly(total: int, count: int) -> list[int]:
	"""Split *total* across *count* styles, giving the remainder to the first rows."""
	total = max(0, int(total or 0))
	count = max(0, int(count or 0))
	if count <= 0:
		return []
	base, remainder = divmod(total, count)
	return [base + (1 if idx < remainder else 0) for idx in range(count)]


def allocate_by_weight(total: int, weights) -> list[int]:
	"""Split *total* in proportion to *weights* (largest-remainder method).

	The result always sums to *total*. Ties in the remainder go to the earlier row.
	When every weight is 0 the total is split evenly.
	"""
	total = max(0, int(total or 0))
	weights = [max(0, int(w or 0)) for w in (weights or [])]
	if not weights:
		return []
	weight_sum = sum(weights)
	if weight_sum <= 0:
		return allocate_evenly(total, len(weights))
	shares = [total * w // weight_sum for w in weights]
	remainders = [total * w % weight_sum for w in weights]
	left = total - sum(shares)
	for idx in sorted(range(len(weights)), key=lambda i: (-remainders[i], i))[:left]:
		shares[idx] += 1
	return shares


def _order_qty(row) -> int:
	value = row.get("order_qty") if isinstance(row, dict) else getattr(row, "order_qty", 0)
	return max(0, int(value or 0))


def allocate_by_order_qty(total: int, rows) -> list[int]:
	"""多款共用: split *total* across styles in proportion to each style's order qty."""
	return allocate_by_weight(total, [_order_qty(row) for row in (rows or [])])


def normalized_allocations(total: int, rows) -> list[int]:
	"""Return per-style quantities that add up to *total*.

	Explicit quantities are kept when they already sum to the total; otherwise the
	total is split by each style's order qty (evenly if none is known), so a shared
	receipt can never lose pieces.
	"""
	rows = list(rows or [])
	if not rows:
		return []
	explicit = [max(0, int((row.get("qty") if isinstance(row, dict) else row.qty) or 0)) for row in rows]
	total = max(0, int(total or 0))
	if explicit and sum(explicit) == total:
		return explicit
	return allocate_by_order_qty(total, rows)


def normalize_category_breakdown(rows) -> list[dict]:
	"""Clean category breakdown rows ({po, label, qty}), dropping blank zero rows."""
	cleaned: list[dict] = []
	for row in rows or []:
		if not isinstance(row, dict):
			continue
		po = str(row.get("po") or "").strip()
		label = str(row.get("label") or "").strip()
		raw_qty = row.get("qty")
		if raw_qty in (None, ""):
			qty = 0
		else:
			try:
				qty = int(raw_qty)
			except (TypeError, ValueError) as exc:
				raise ValueError("分类明细数量格式无效") from exc
		if qty < 0:
			raise ValueError("分类明细数量不能为负数")
		if not po and not label and qty == 0:
			continue
		cleaned.append({"po": po, "label": label, "qty": qty})
	return cleaned


def category_breakdown_total(rows) -> int:
	"""Sum non-negative quantities across category breakdown rows."""
	return sum(max(0, int((row.get("qty") if isinstance(row, dict) else row.qty) or 0)) for row in (rows or []))


def validate_category_breakdown(rows, *, require_non_empty: bool = False) -> tuple[list[dict], int]:
	"""Validate category breakdown rows and return (cleaned_rows, total_qty)."""
	cleaned = normalize_category_breakdown(rows)
	for row in cleaned:
		if row["qty"] > 0 and not row["po"] and not row["label"]:
			raise ValueError("存在未填写 PO 或类型名称的分类明细行")
	total = category_breakdown_total(cleaned)
	if require_non_empty and (not cleaned or total <= 0):
		raise ValueError("已启用分类明细，请至少填写一行 PO 或类型和大于 0 的数量")
	return cleaned, total
