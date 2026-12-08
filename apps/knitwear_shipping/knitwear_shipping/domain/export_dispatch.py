"""Value validation for truck dispatches."""

from __future__ import annotations

import base64
import binascii
import json
import re
from datetime import date
from struct import unpack
from zlib import crc32


PNG_PREFIX = "data:image/png;base64,"
PNG_HEADER = b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR"
PNG_END = b"\x00\x00\x00\x00IEND\xaeB\x60\x82"
MAX_SIGNATURE_LENGTH = 1_400_000


def whole_number(value, field: str, *, minimum: int = 0) -> int:
	if not re.fullmatch(r"[0-9]{1,10}", str(value)) or not minimum <= int(value) <= 2_147_483_647:
		raise ValueError(f"{field}必须为大于或等于 {minimum} 的整数")
	return int(value)


def validate_signature(value: str) -> str:
	if not isinstance(value, str) or len(value) > MAX_SIGNATURE_LENGTH or not value.startswith(PNG_PREFIX):
		raise ValueError("请提供有效的 PNG 手写签名")
	try:
		content = base64.b64decode(value[len(PNG_PREFIX):], validate=True)
	except (ValueError, binascii.Error):
		raise ValueError("请提供有效的 PNG 手写签名") from None
	if len(content) < 57 or not content.startswith(PNG_HEADER) or not content.endswith(PNG_END):
		raise ValueError("请提供有效的 PNG 手写签名")
	width, height = unpack(">II", content[16:24])
	if not (1 <= width <= 2048 and 1 <= height <= 2048):
		raise ValueError("签名图片尺寸超出允许范围")
	offset = 8
	image_end = len(content) - len(PNG_END)
	has_pixels = False
	while offset < image_end:
		if image_end - offset < 12:
			raise ValueError("签名图片结构有误")
		length, kind = unpack(">I4s", content[offset:offset + 8])
		chunk_end = offset + 8 + length
		if chunk_end + 4 > image_end or kind == b"IEND":
			raise ValueError("签名图片结构有误")
		(checksum,) = unpack(">I", content[chunk_end:chunk_end + 4])
		if crc32(content[offset + 4:chunk_end]) != checksum:
			raise ValueError("签名图片内容有误")
		has_pixels = has_pixels or (kind == b"IDAT" and length > 0)
		offset = chunk_end + 4
	if not has_pixels:
		raise ValueError("签名图片没有图像数据")
	return PNG_PREFIX + base64.b64encode(content).decode("ascii")


def actual_quantities(values, line_ids) -> dict[str, tuple[int, int]]:
	if isinstance(values, str):
		try:
			values = json.loads(values)
		except ValueError:
			raise ValueError("请为每行填写实际箱数和件数") from None
	if not isinstance(values, list) or len(values) != len(line_ids):
		raise ValueError("请为每行填写实际箱数和件数")
	quantities: dict[str, tuple[int, int]] = {}
	known = set(line_ids)
	for row in values:
		key = row.get("name") if isinstance(row, dict) else None
		if not isinstance(key, str) or key not in known or key in quantities:
			raise ValueError("实际数量行与本派车单不匹配")
		quantities[key] = (
			whole_number(row.get("actual_cartons"), "实际箱数"),
			whole_number(row.get("actual_pieces"), "实际件数"),
		)
		if quantities[key][0] and not quantities[key][1]:
			raise ValueError("有出口箱数的明细行必须填写出口件数")
	if not any(pieces for _, pieces in quantities.values()):
		raise ValueError("至少一行的实际出口件数须大于 0")
	return quantities


def iso_date(value, field: str) -> date:
	try:
		return date.fromisoformat(str(value))
	except (ValueError, TypeError):
		raise ValueError(f"请选择有效的{field}") from None


def voucher_number(dispatch_name: str, revision: int) -> str:
	return dispatch_name if revision == 0 else f"{dispatch_name}-{revision}"
