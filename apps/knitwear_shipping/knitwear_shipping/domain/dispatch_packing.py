"""Exact carton volumes and minimum-truck fleet suggestions."""

import json
import re
from decimal import Decimal, ROUND_CEILING, localcontext

from knitwear_shipping.domain.export_dispatch import whole_number


TRUCKS = ((2.5, Decimal("13")), (5, Decimal("26.5")), (10, Decimal("53")))
DIMENSIONS = ("length_cm", "width_cm", "height_cm")


def _positive(value, label, places):
    text = str(value).strip()
    if not re.fullmatch(rf"[0-9]{{1,9}}(?:\.[0-9]{{1,{places}}})?", text) or Decimal(text) <= 0:
        raise ValueError(f"{label}必须为正数，最多 {places} 位小数")
    return Decimal(text)


def _decode(value):
    if isinstance(value, str):
        try:
            return json.loads(value, parse_float=Decimal)
        except ValueError as exc:
            raise ValueError("装箱明细格式不正确") from exc
    return value


def volume_text(volume):
    # Show enough precision to distinguish loads just above a truck's capacity.
    return format(volume.quantize(Decimal("0.000001"), rounding=ROUND_CEILING), "f")


def _line_packing(value):
    groups = _decode(value) if value else []
    if not isinstance(groups, list):
        raise ValueError("装箱明细必须为列表")
    normalized, count, volume = [], 0, Decimal(0)
    for group in groups:
        if not isinstance(group, dict):
            raise ValueError("装箱明细格式不正确")
        cartons = whole_number(group.get("cartons"), "箱数", minimum=1)
        label = str(group.get("label") or "").strip()
        if len(label) > 80:
            raise ValueError("箱型备注不能超过 80 个字符")
        sizes = [group.get(field) for field in DIMENSIONS]
        manual = group.get("manual_cbm")
        has_sizes = any(value not in (None, "", 0, "0") for value in sizes)
        has_manual = manual not in (None, "", 0, "0")
        if has_sizes and has_manual:
            raise ValueError("同一组纸箱只能填写长宽高或该组总体积")
        row = {"label": label, "cartons": cartons}
        if has_manual:
            amount = _positive(manual, "该组总体积", 6)
            row["manual_cbm"] = format(amount, "f")
        else:
            length, width, height = [_positive(value, "箱尺寸（cm）", 2) for value in sizes]
            amount = length * width * height * cartons / 1_000_000
            row.update(zip(DIMENSIONS, map(str, (length, width, height))))
        normalized.append(row)
        volume += amount
        count += cartons
    if count > 2_147_483_647:
        raise ValueError("累计箱数超出系统允许范围")
    return normalized, count, volume


def suggest_trucks(volume):
    if volume <= 0:
        return []
    largest_tons, largest = TRUCKS[-1]
    count = int((volume / largest).to_integral_value(rounding=ROUND_CEILING))
    remaining = volume - largest * (count - 1)
    # Two substitutions of a smaller truck would lose at least 53 m³,
    # exceeding the spare volume of the minimum-size fleet.
    last_tons, _ = next(truck for truck in TRUCKS if truck[1] >= remaining)
    if last_tons == largest_tons:
        return [{"tons": largest_tons, "count": count}]
    result = [{"tons": largest_tons, "count": count - 1}] if count > 1 else []
    return result + [{"tons": last_tons, "count": 1}]


def packing_summary(values):
    values = _decode(values)
    if not isinstance(values, list):
        raise ValueError("请选择出货明细")
    with localcontext() as ctx:
        ctx.prec = 80
        lines = [_line_packing(value) for value in values]
        volume = sum((line[2] for line in lines), Decimal(0))
        if volume > TRUCKS[-1][1] * 2_147_483_647:
            raise ValueError("累计预计体积超出系统允许范围")
        missing = sum(not line[0] for line in lines)
        fleet = suggest_trucks(volume) if not missing else []
        return {
            "lines": [
                {"groups": groups, "cartons": count, "cbm": volume_text(amount)}
                for groups, count, amount in lines
            ],
            "total_cbm": volume_text(volume),
            "missing_lines": missing,
            "suggested_count": sum(row["count"] for row in fleet),
            "suggestion": " + ".join(f'{row["count"]} × {row["tons"]:g} 吨' for row in fleet),
        }
