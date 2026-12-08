"""Pure Python textile lab standards: official moisture regain, blended moisture content, shrinkage, count, and gray scale."""

from __future__ import annotations

from yarn_management.domain.constants import DEFAULT_FIBER_STANDARDS, GRAY_SCALE_NUMERIC


def default_fiber_standards_map() -> dict[str, dict]:
	return {row["fiber_name"]: dict(row) for row in DEFAULT_FIBER_STANDARDS}


def _float_or_default(value, default: float) -> float:
	return default if value is None or value == "" else float(value)


def regain_to_moisture_content(regain_pct: float) -> float:
	"""Convert official moisture regain R% to moisture content M% = R / (100 + R) * 100."""
	r = float(regain_pct or 0.0)
	if r <= 0:
		return 0.0
	return round((r / (100.0 + r)) * 100.0, 2)


def compute_blend_standards(
	blend_items: list[dict] | tuple[dict, ...],
	fiber_standards_map: dict[str, dict] | None = None,
) -> dict:
	"""Calculate weighted moisture regain, moisture content, shrinkage, and count standards for a blend."""
	items = [x for x in (blend_items or ()) if x and (x.get("fiber") or "").strip()]
	if not items:
		raise ValueError("请至少选择一种纱线成分")

	std_map = fiber_standards_map or default_fiber_standards_map()
	total_pct = 0.0
	weighted_regain = 0.0
	weighted_tol = 0.0
	weighted_len_min = 0.0
	weighted_len_max = 0.0
	weighted_wid_min = 0.0
	weighted_wid_max = 0.0
	weighted_count_tol = 0.0
	parts: list[str] = []

	for item in items:
		fiber = str(item.get("fiber") or "").strip()
		try:
			pct = float(item.get("percentage") or 0)
		except (TypeError, ValueError) as exc:
			raise ValueError(f"成分【{fiber}】比例必须为数字") from exc
		if pct <= 0 or pct > 100:
			raise ValueError(f"成分【{fiber}】比例必须在 0~100% 之间")
		if fiber not in std_map:
			raise ValueError(f"未找到纱线成分标准: {fiber}")

		std = std_map[fiber]
		w = pct / 100.0
		total_pct += pct
		weighted_regain += _float_or_default(std.get("official_regain_pct"), 0.0) * w
		weighted_tol += _float_or_default(std.get("regain_tolerance_pct"), 1.5) * w
		weighted_len_min += _float_or_default(std.get("shrinkage_len_min"), -5.0) * w
		weighted_len_max += _float_or_default(std.get("shrinkage_len_max"), 3.0) * w
		weighted_wid_min += _float_or_default(std.get("shrinkage_wid_min"), -5.0) * w
		weighted_wid_max += _float_or_default(std.get("shrinkage_wid_max"), 3.0) * w
		weighted_count_tol += _float_or_default(std.get("count_tolerance_pct"), 3.5) * w

		pct_str = f"{int(pct)}" if abs(pct - round(pct)) < 1e-6 else f"{pct:.1f}"
		parts.append(f"{pct_str}% {fiber}")

	if abs(total_pct - 100.0) > 0.1:
		raise ValueError(f"纱线各成分比例之和必须为 100%（当前合计 {total_pct:.1f}%）")

	regain_rounded = round(weighted_regain, 2)
	return {
		"composition_text": " + ".join(parts),
		"standard_regain_pct": regain_rounded,
		"standard_moisture_pct": regain_to_moisture_content(regain_rounded),
		"regain_tolerance_pct": round(weighted_tol, 2),
		"shrinkage_len_min": round(weighted_len_min, 2),
		"shrinkage_len_max": round(weighted_len_max, 2),
		"shrinkage_wid_min": round(weighted_wid_min, 2),
		"shrinkage_wid_max": round(weighted_wid_max, 2),
		"count_tolerance_pct": round(weighted_count_tol, 2),
	}


def evaluate_yarn_count(
	nominal_nm: float | None,
	measured_nm: float | None,
	tolerance_pct: float = 3.5,
) -> dict:
	if not nominal_nm or not measured_nm or float(nominal_nm) <= 0 or float(measured_nm) <= 0:
		return {"deviation_pct": None, "result": ""}
	nom = float(nominal_nm)
	meas = float(measured_nm)
	dev = round(((meas - nom) / nom) * 100.0, 2)
	tol = abs(_float_or_default(tolerance_pct, 3.5))
	return {"deviation_pct": dev, "result": "PASS" if abs(dev) <= tol else "FAIL"}


def evaluate_gray_scale(grade: str | None, min_pass_grade: str = "4") -> str:
	g = (grade or "").strip()
	if not g:
		return ""
	if g not in GRAY_SCALE_NUMERIC:
		raise ValueError(f"无效灰度色卡等级: {g}")
	min_g = (min_pass_grade or "4").strip()
	threshold = GRAY_SCALE_NUMERIC.get(min_g, 4.0)
	return "PASS" if GRAY_SCALE_NUMERIC[g] >= threshold else "FAIL"


def evaluate_shrinkage(
	before_len: float | None,
	after_len: float | None,
	before_wid: float | None,
	after_wid: float | None,
	len_min: float = -5.0,
	len_max: float = 3.0,
	wid_min: float = -5.0,
	wid_max: float = 3.0,
) -> dict:
	len_pct = None
	wid_pct = None
	failed = False

	if float(before_len or 0) > 0 and float(after_len or 0) > 0:
		len_pct = round(((float(after_len) - float(before_len)) / float(before_len)) * 100.0, 2)
		if len_pct < float(len_min) or len_pct > float(len_max):
			failed = True

	if float(before_wid or 0) > 0 and float(after_wid or 0) > 0:
		wid_pct = round(((float(after_wid) - float(before_wid)) / float(before_wid)) * 100.0, 2)
		if wid_pct < float(wid_min) or wid_pct > float(wid_max):
			failed = True

	return {
		"length_shrinkage_pct": len_pct,
		"width_shrinkage_pct": wid_pct,
		"result": ("FAIL" if failed else "PASS") if len_pct is not None and wid_pct is not None else "",
	}


def evaluate_moisture(
	measured_value: float | None,
	standard_moisture_pct: float,
	standard_regain_pct: float,
	tolerance_pct: float = 1.5,
	mode: str = "含水率 %",
) -> dict:
	if measured_value in (None, ""):
		return {"diff_pct": None, "result": ""}
	meas = float(measured_value)
	is_regain = "回潮" in str(mode or "")
	target = float(standard_regain_pct or 0.0) if is_regain else float(standard_moisture_pct or 0.0)
	diff = round(meas - target, 2)
	tol = abs(_float_or_default(tolerance_pct, 1.5))
	return {"diff_pct": diff, "result": "PASS" if abs(diff) <= tol else "FAIL"}
