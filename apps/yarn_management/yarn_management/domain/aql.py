"""Pure Python ISO 2859-1 AQL 2.5 sampling (bags & weight) and yarn QC verdict evaluation."""

from __future__ import annotations

SIZES = (2, 3, 5, 8, 13, 20, 32, 50, 80, 125, 200, 315, 500, 800, 1250)
LOT_MAX = (8, 15, 25, 50, 90, 150, 280, 500, 1200, 3200, 10000, 35000, 150000, 500000, 10**12)
BASE_25 = (0, 0, 0, 0, 1, 1, 2, 3, 5, 7, 10, 14, 21, 30, 44)
STEPS = {
	0.1: -7,
	0.15: -6,
	0.25: -5,
	0.4: -4,
	0.65: -3,
	1.0: -2,
	1.5: -1,
	2.5: 0,
	4.0: 1,
	6.5: 2,
}
SEV_RANK = {"Minor": 1, "Major": 2, "Critical": 3}


def lookup_aql_sample_size(lot_units: int | float | None, inspection_level: str = "II") -> int:
	lot = int(round(float(lot_units or 0)))
	if lot <= 0:
		return 0
	idx = len(LOT_MAX) - 1
	for i, upper in enumerate(LOT_MAX):
		if lot <= upper:
			idx = i
			break
	level = (inspection_level or "II").strip().upper()
	if level == "I":
		idx = max(0, idx - 1)
	elif level == "III":
		idx = min(len(SIZES) - 1, idx + 1)
	sample = SIZES[idx]
	return min(sample, lot) if lot < sample else sample


def _acceptance_number(sample_n: int, aql_value: float) -> int:
	if sample_n <= 0:
		return 0
	pos = 0
	for i, size in enumerate(SIZES):
		if sample_n >= size:
			pos = i
	step = STEPS.get(round(float(aql_value), 2), 0)
	j = pos + step
	if j < 0:
		return 0
	if j >= len(BASE_25):
		return BASE_25[-1]
	return BASE_25[j]


def compute_yarn_aql_plan(
	lot_bags: int | float | None,
	lot_weight_kg: float | None,
	inspection_level: str = "II",
	sample_bags: int | float | None = None,
	sample_weight_kg: float | None = None,
	aql_major: float = 2.5,
	aql_minor: float = 4.0,
) -> dict:
	"""Compute ISO 2859-1 AQL 2.5 sample bags, proportional sample weight (kg), and Ac/Re."""
	bags = int(lot_bags or 0)
	weight = float(lot_weight_kg or 0.0)
	if sample_bags not in (None, ""):
		req_bags = int(sample_bags)
		if req_bags < 0:
			raise ValueError("实际抽检包数不能为负数")
		if bags > 0 and req_bags > bags:
			raise ValueError(f"实际抽检包数 ({req_bags}) 不能大于来料总包数 ({bags})")
	lot_basis = bags if bags > 0 else max(0, int(round(weight)))
	aql_bags = lookup_aql_sample_size(lot_basis, inspection_level)

	if weight > 0 and lot_basis > 0:
		aql_weight = round(min(weight, weight * (aql_bags / lot_basis)), 2)
	else:
		aql_weight = 0.0

	eff_bags = int(sample_bags or 0) or aql_bags
	eff_weight = float(sample_weight_kg or 0.0) or aql_weight
	ac_major = _acceptance_number(eff_bags, float(aql_major or 2.5))
	ac_minor = _acceptance_number(eff_bags, float(aql_minor or 4.0))

	return {
		"aql_sample_bags": aql_bags,
		"aql_sample_weight_kg": aql_weight,
		"sample_bags": eff_bags,
		"sample_weight_kg": round(eff_weight, 2),
		"ac_major": ac_major,
		"re_major": ac_major + 1,
		"ac_minor": ac_minor,
		"re_minor": ac_minor + 1,
	}


def tally_defect_rows(rows: list[dict] | tuple[dict, ...] | None) -> dict[str, int]:
	rows = list(rows or ())
	counts = {"Critical": 0, "Major": 0, "Minor": 0}
	piece_sev: dict[int, str] = {}
	group_qty: dict[int, int] = {}
	total_defect_points = 0

	for row in rows:
		qty = max(1, int(row.get("qty") or 0))
		defect_qty = int(row.get("defect_qty") or 0) or qty
		if defect_qty < qty:
			raise ValueError("疵点数量不能小于疵品数量")
		total_defect_points += defect_qty
		if int(row.get("is_child") or 0):
			continue
		ino = int(row.get("item_no") or 0)
		if ino > 0:
			if ino in group_qty:
				raise ValueError(f"疵品组的起始编号重复：{ino}")
			group_qty[ino] = qty

	previous_end = 0
	for start, qty in sorted(group_qty.items()):
		if start < previous_end:
			raise ValueError(f"疵品组的编号区间重叠：{start}")
		previous_end = start + qty

	untracked_defective_pcs = 0
	for row in rows:
		cat = (row.get("category") or "").strip()
		if cat not in SEV_RANK:
			continue
		ino = int(row.get("item_no") or 0)
		qty = max(1, int(row.get("qty") or 0))
		is_child = int(row.get("is_child") or 0)
		if is_child and ino > 0:
			start = ino
			if ino not in group_qty:
				raise ValueError(f"同件疵点缺少对应的疵品组：{ino}")
			span = group_qty[ino]
		elif ino > 0:
			start = ino
			span = qty
		else:
			counts[cat] += qty
			untracked_defective_pcs += qty
			continue

		for piece in range(start, start + max(1, span)):
			prev = piece_sev.get(piece)
			if not prev or SEV_RANK[cat] > SEV_RANK[prev]:
				piece_sev[piece] = cat

	for cat in piece_sev.values():
		counts[cat] += 1

	return {
		"Critical": counts["Critical"],
		"Major": counts["Major"],
		"Minor": counts["Minor"],
		"total_defective_pcs": len(piece_sev) + untracked_defective_pcs,
		"total_defect_points": total_defect_points,
	}


def evaluate_overall_yarn_verdict(
	defect_counts: dict[str, int],
	ac_major: int,
	ac_minor: int,
	lab_results: list[str] | tuple[str, ...] | None = None,
) -> str:
	results = tuple((result or "").strip().upper() for result in (lab_results or ()))
	if len(results) != 4 or any(result not in ("PASS", "FAIL") for result in results):
		return ""

	if int(defect_counts.get("Critical") or 0) > 0:
		return "FAIL"
	if int(defect_counts.get("Major") or 0) > int(ac_major or 0):
		return "FAIL"
	if int(defect_counts.get("Minor") or 0) > int(ac_minor or 0):
		return "FAIL"
	return "FAIL" if "FAIL" in results else "PASS"
