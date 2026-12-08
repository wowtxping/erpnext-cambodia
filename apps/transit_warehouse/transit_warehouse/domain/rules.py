"""Pure rules for the transit warehouse (no Frappe imports, unit-testable offline).

外发单 (Transit Dispatch) = work sent from the transit warehouse to one 组别 for
one 工序 in one area (织机 / 缝盘 / 后整). 收货单 (Transit Receipt) records what came
back against one dispatch. Quantities may be split by customer PO × colour ×
size (细数), using the production order's breakdown as the template.
"""

from __future__ import annotations

import json

ROLE_MANAGER = "Transit Warehouse Manager"
ROLE_USER = "Transit Warehouse User"
ALL_TRANSIT_ROLES = (ROLE_MANAGER, ROLE_USER)  # 中转仓自己的人
# 分厂收货员：能登录 App，只能看 / 签收发给自己分厂（Transit Factory 里登记的组别）的发货单
ROLE_FACTORY = "Transit Factory Receiver"
ALL_ROLES = ALL_TRANSIT_ROLES + (ROLE_FACTORY,)
ROLE_PROFILE_MAP = {
	ROLE_MANAGER: "中转仓-主管",
	ROLE_USER: "中转仓-收发员",
	ROLE_FACTORY: "中转仓-分厂收货员",
}

STAGE_KNITTING = "织机"
STAGE_LINKING = "缝盘"
STAGE_FINISHING = "后整"
STAGES = (STAGE_KNITTING, STAGE_LINKING, STAGE_FINISHING)

# Same 组别 sets as the 质检单 group picker: 织机组别 for knitting,
# 基础组别 + 缝盘后整组别 for linking and finishing.
KNITTING_GROUP_ROWS = (
	("A", "S", "XY", "FX", "DFHD"),
	("FQ", "SYM", "JYF", "XT", "HX"),
	("HT", "HS", "YX", "JH"),
	("GL", "XR", "BL", "ZCZ"),
)
BASE_GROUP_ROWS = (
	("A", "S", "C", "2", "3"),
	("1", "4", "6", "9", "11"),
	("12", "13", "16", "18", "19", "21"),
	("8", "10", "15", "20"),
)
LINKING_FINISHING_EXTRA_ROWS = (
	("YX", "SX", "JY", "XT", "SF"),
	("SYM", "FX", "YDJ", "YDC", "JN"),
	("JH", "LF", "GL", "GT", "YF"),
)
LINKING_FINISHING_GROUP_ROWS = BASE_GROUP_ROWS + LINKING_FINISHING_EXTRA_ROWS
# 后整多一个组别 5（Ping 2026-12-07），缝盘没有；放在第 4 行最前
FINISHING_GROUP_ROWS = BASE_GROUP_ROWS[:3] + (("5",) + BASE_GROUP_ROWS[3],) + LINKING_FINISHING_EXTRA_ROWS

STATUS_OUT = "未收回"
STATUS_PARTIAL = "部分收回"
STATUS_DONE = "已收齐"
# 组别把货全部转发给别的组别、自己一件也没交回：欠数 0，但不算「已收齐」
STATUS_ALL_TRANSFERRED = "已全部转出"
RECEIVE_STATUSES = (STATUS_OUT, STATUS_PARTIAL, STATUS_DONE, STATUS_ALL_TRANSFERRED)

FILTER_OPEN = "open"
FILTER_DONE = "done"
FILTER_ALL = "all"

# 发出日期快捷范围：今天 / 本周（周一起）/ 本月
PERIOD_TODAY = "today"
PERIOD_WEEK = "week"
PERIOD_MONTH = "month"
PERIODS = (PERIOD_TODAY, PERIOD_WEEK, PERIOD_MONTH)


def period_range(period, today):
	"""(from_date, to_date) as date objects for 今天 / 本周 / 本月, or (None, None)."""
	from datetime import timedelta

	if period == PERIOD_TODAY:
		return today, today
	if period == PERIOD_WEEK:
		start = today - timedelta(days=today.weekday())
		return start, start + timedelta(days=6)
	if period == PERIOD_MONTH:
		start = today.replace(day=1)
		nxt = (start + timedelta(days=32)).replace(day=1)
		return start, nxt - timedelta(days=1)
	return None, None

# Seed 工序 so the dropdown is not empty on day one; users add the rest.
# 后整工序（Ping 2026-12-05 给的完整清单 12 个，按这个顺序显示）
FINISHING_PROCESSES = (
	"单烫", "查补烫", "车唛查补烫", "车唛查补烫包装", "查补照灯", "洗水",
	"洗水车唛查补烫", "洗水车唛查补烫包装", "包装", "查补烫包装", "烫包装", "挑拉链",
)
# 缝盘工序：原有「缝盘」「上领」+ Ping 2026-12-06 发的发出工序清单（去掉 Excel 里的字母编号，
# 如「D2.上领」=「上领」），按清单顺序显示。
LINKING_PROCESSES = (
	"缝盘", "上袖埋夹", "埋夹", "上领", "挑撞", "挑嘴", "补衣", "缝挑", "织缝挑", "织片连吓栏",
)
DEFAULT_PROCESSES = (
	(("织片", STAGE_KNITTING),)
	+ tuple((name, STAGE_LINKING) for name in LINKING_PROCESSES)
) + tuple((name, STAGE_FINISHING) for name in FINISHING_PROCESSES)


def group_rows(stage):
	if stage == STAGE_KNITTING:
		return KNITTING_GROUP_ROWS
	if stage == STAGE_LINKING:
		return LINKING_FINISHING_GROUP_ROWS
	if stage == STAGE_FINISHING:
		return FINISHING_GROUP_ROWS
	raise ValueError("未知区域：{}".format(stage))


def group_order(stage):
	"""组别 in picker order for an area (duplicates removed)."""
	seen = []
	for row in group_rows(stage):
		for group in row:
			if group not in seen:
				seen.append(group)
	return seen


def is_valid_group(stage, group):
	return stage in STAGES and (group or "").strip() in group_order(stage)


def to_qty(value):
	"""Whole pieces >= 0. Blank counts as 0; fractions and negatives are rejected."""
	if value in (None, ""):
		return 0
	if isinstance(value, bool):
		raise ValueError("数量必须是整数")
	if isinstance(value, float):
		if not value.is_integer():
			raise ValueError("数量必须是整数")
		value = int(value)
	if isinstance(value, str):
		text = value.strip().replace(",", "")
		if not text:
			return 0
		try:
			number = float(text)
		except ValueError as exc:
			raise ValueError("数量必须是整数") from exc
		if not number.is_integer():
			raise ValueError("数量必须是整数")
		value = int(number)
	value = int(value)
	if value < 0:
		raise ValueError("数量不能是负数")
	return value


def cell_key(po_no, color, size):
	return ((po_no or "").strip(), (color or "").strip(), (size or "").strip())


def normalize_cells(items):
	"""[{po_no, color_name, size_code, qty}] -> {(po, colour, size): qty}, zeros dropped, duplicates summed."""
	cells = {}
	for item in items or ():
		key = cell_key(item.get("po_no"), item.get("color_name"), item.get("size_code"))
		if not key[1] or not key[2]:
			raise ValueError("每行细数都要有颜色和尺码")
		qty = to_qty(item.get("qty"))
		if qty:
			cells[key] = cells.get(key, 0) + qty
	return cells


def cells_to_items(cells):
	return [
		{"po_no": po, "color_name": color, "size_code": size, "qty": qty}
		for (po, color, size), qty in cells.items() if qty
	]


def receive_status(sent, received):
	if received <= 0:
		return STATUS_OUT
	if received >= sent:
		return STATUS_DONE
	return STATUS_PARTIAL


def dispatch_totals(qty, receipts, transferred=0):
	"""qty sent, receipt qtys and qty 转发 to other groups -> (received, owed, status).

	转发出去的部分由接手组别的外发单欠着，所以这里的欠数 = 外发 − 收回 − 转出。
	"""
	received = sum(int(r or 0) for r in receipts)
	transferred = int(transferred or 0)
	net = qty - transferred
	if net <= 0 and received <= 0 and transferred > 0:
		return received, 0, STATUS_ALL_TRANSFERRED
	return received, max(net - received, 0), receive_status(net, received)


def check_dispatch(qty, cells, received=0, received_cells=None, transferred=0):
	"""Errors for a dispatch's qty / 细数 (also after receipts already exist)."""
	errors = []
	if qty <= 0:
		errors.append("外发数量必须大于 0")
	if cells and sum(cells.values()) != qty:
		errors.append("细数合计 {} 和外发数量 {} 不一致".format(sum(cells.values()), qty))
	if received + int(transferred or 0) > qty:
		done = received + int(transferred or 0)
		errors.append("已经收回 / 转出 {} 件，外发数量不能少于 {}".format(done, done))
	if cells and received_cells:
		for key, got in received_cells.items():
			if got > cells.get(key, 0):
				errors.append("{} {} {} 已收回 {} 件，外发细数不能少于 {}".format(
					key[0] or "-", key[1], key[2], got, got))
	return errors


def check_receipt(sent_qty, sent_cells, received_before, received_cells_before, qty, cells):
	"""Errors for a new receipt. Can't receive more than is still out, overall or per 细数 cell."""
	errors = []
	owed = sent_qty - received_before
	if qty <= 0:
		errors.append("收货数量必须大于 0")
	elif qty > owed:
		errors.append("收货 {} 件超过欠数 {} 件".format(qty, max(owed, 0)))
	if cells:
		if sum(cells.values()) != qty:
			errors.append("细数合计 {} 和收货数量 {} 不一致".format(sum(cells.values()), qty))
		if not sent_cells:
			errors.append("这张外发单没有填细数，收货不能按细数填写")
		else:
			for key, got in cells.items():
				left = sent_cells.get(key, 0) - (received_cells_before or {}).get(key, 0)
				if got > left:
					errors.append("{} {} {} 只欠 {} 件，不能收 {} 件".format(
						key[0] or "-", key[1], key[2], max(left, 0), got))
	return errors


def matches_filters(row, filters):
	"""row: dict with style_no, production_order, work_group, work_process, owed_qty, dispatch_time (str)."""
	text = (filters.get("style") or "").strip().casefold()
	if text and text not in (row.get("style_no") or "").casefold() and text not in (row.get("production_order") or "").casefold():
		return False
	groups = filters.get("work_groups") or []
	if groups and row.get("work_group") not in groups:
		return False
	processes = filters.get("processes") or []
	if processes and row.get("work_process") not in processes:
		return False
	status = filters.get("status") or FILTER_OPEN
	owed = int(row.get("owed_qty") or 0)
	if status == FILTER_OPEN and owed <= 0:
		return False
	if status == FILTER_DONE and owed > 0:
		return False
	day = str(row.get("dispatch_time") or "")[:10]
	if filters.get("from_date") and day < filters["from_date"]:
		return False
	if filters.get("to_date") and day > filters["to_date"]:
		return False
	return True


def net_qty(row):
	"""外发数量减去转发给别的组别的数量。"""
	return int(row.get("qty") or 0) - int(row.get("transferred_qty") or 0)


def build_board(rows, filters=None, sort="desc"):
	"""Group dispatch rows into 织机 / 缝盘 / 后整 areas, then 组别 (picker order), cards by 发出时间."""
	filters = filters or {}
	newest_first = sort != "asc"
	areas = []
	for stage in STAGES:
		picked = [r for r in rows if r.get("stage") == stage and matches_filters(r, filters)]
		picked.sort(key=lambda r: (str(r.get("dispatch_time") or ""), r.get("name") or ""), reverse=newest_first)
		order = group_order(stage)
		groups = {}
		for row in picked:
			groups.setdefault(row.get("work_group") or "", []).append(row)
		names = sorted(groups, key=lambda g: (order.index(g) if g in order else len(order), g))
		group_list = []
		for name in names:
			cards = groups[name]
			group_list.append({
				"work_group": name,
				"count": len(cards),
				# 发 = 本组实际要交回的数（外发 − 转出），这样 发 = 收 + 欠，转发不会重复算
				"qty": sum(net_qty(c) for c in cards),
				"received_qty": sum(int(c.get("received_qty") or 0) for c in cards),
				"owed_qty": sum(int(c.get("owed_qty") or 0) for c in cards),
				"cards": cards,
			})
		areas.append({
			"stage": stage,
			"count": len(picked),
			"qty": sum(g["qty"] for g in group_list),
			"received_qty": sum(g["received_qty"] for g in group_list),
			"owed_qty": sum(g["owed_qty"] for g in group_list),
			"groups": group_list,
		})
	return areas


# ---- 发货单（Transit Shipment）：草稿 → 签名确认发货 = 在途 → 外发收货人扫码签收 = 已签收；经理可取消
SHIP_DRAFT = "草稿"
SHIP_IN_TRANSIT = "在途"
SHIP_SIGNED = "已签收"
SHIP_CANCELLED = "已取消"
SHIP_STATUSES = (SHIP_DRAFT, SHIP_IN_TRANSIT, SHIP_SIGNED, SHIP_CANCELLED)

MAX_SIGNATURE_BYTES = 400 * 1024
SIGNATURE_PREFIX = "data:image/png;base64,"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


# 保存的签名：裁掉空白后缩到不超过 480×240，灰度 PNG，一般 5–15 KB
SIGNATURE_MAX_W = 480
SIGNATURE_MAX_H = 240
SIGNATURE_PAD = 12
# 0–255 灰度映射成 4 级（黑 / 深灰 / 浅灰 / 白），给 PIL Image.point 用
SIGNATURE_GRAY_LEVELS = [min(3, v // 64) * 85 for v in range(256)]


def signature_box(width, height, bbox, max_w=SIGNATURE_MAX_W, max_h=SIGNATURE_MAX_H, pad=SIGNATURE_PAD):
	"""Crop box around the ink (bbox from the image, or None) plus padding, and the final size that fits max_w×max_h.

	Returns ((left, top, right, bottom), (out_w, out_h)); never upscales.
	"""
	if bbox:
		left, top, right, bottom = bbox
		box = (max(0, left - pad), max(0, top - pad), min(width, right + pad), min(height, bottom + pad))
	else:
		box = (0, 0, width, height)
	w, h = box[2] - box[0], box[3] - box[1]
	scale = min(1.0, max_w / float(w), max_h / float(h))
	return box, (max(1, int(round(w * scale))), max(1, int(round(h * scale))))


def check_signature(data):
	"""A touch signature must be a non-trivial PNG data URL under the size cap. Returns the data URL."""
	import base64
	import binascii

	if not isinstance(data, str) or not data.startswith(SIGNATURE_PREFIX):
		raise ValueError("请先签名")
	raw_b64 = data[len(SIGNATURE_PREFIX):]
	if len(raw_b64) > MAX_SIGNATURE_BYTES * 4 // 3 + 4:
		raise ValueError("签名图片太大")
	try:
		raw = base64.b64decode(raw_b64, validate=True)
	except (binascii.Error, ValueError) as exc:
		raise ValueError("签名图片格式不对") from exc
	if not raw.startswith(PNG_MAGIC):
		raise ValueError("签名图片格式不对")
	if len(raw) < 200:
		raise ValueError("请先签名")
	return data


def optional_count(value):
	"""包数：可不填（0），填了必须是 0–9999 的整数。"""
	text = str(value if value is not None else "").strip()
	if not text:
		return 0
	if not text.isdigit() or int(text) > 9999:
		raise ValueError("包数要填 0–9999 的整数")
	return int(text)


def clean_plate(value):
	"""车牌号：可不填；去掉多余空格，统一大写，最长 20 字。"""
	return " ".join(str(value or "").split()).upper()[:20]


MAX_PHOTOS = 2


def clean_photo_url(value):
	"""发货单照片：只收本站上传的文件地址（/files/… 或 /private/files/…），别的清空。"""
	url = str(value or "").strip()
	if not url:
		return ""
	if not (url.startswith("/files/") or url.startswith("/private/files/")) or ".." in url or len(url) > 300:
		raise ValueError("照片地址不对，请重新上传")
	return url


def clean_photos(values):
	"""[url, …] → up to two cleaned urls (blanks dropped)."""
	if isinstance(values, str):
		values = [values]
	urls = [clean_photo_url(v) for v in values or []]
	urls = [u for u in urls if u]
	if len(urls) > MAX_PHOTOS:
		raise ValueError("最多两张照片")
	return urls


def shipment_lines(lines):
	"""Clean 发货单 rows [{production_order, process, qty}] → errors list + cleaned rows (blank rows dropped)."""
	errors, clean = [], []
	for idx, line in enumerate(lines or [], 1):
		if not isinstance(line, dict):
			errors.append("第 {} 行格式不对".format(idx))
			continue
		order = (line.get("production_order") or "").strip()
		process = (line.get("process") or line.get("work_process") or "").strip()
		try:
			qty = to_qty(line.get("qty"))
		except ValueError as exc:
			errors.append("第 {} 行：{}".format(idx, exc))
			continue
		if not order and not process and not qty:
			continue
		if not order:
			errors.append("第 {} 行：请搜索款号".format(idx))
		elif not process:
			errors.append("第 {} 行：请选择工序".format(idx))
		else:
			color_errors, colors = color_lines(line.get("colors"))
			if color_errors:
				errors.extend("第 {} 款{}".format(idx, e) for e in color_errors)
				continue
			if colors:
				qty = sum(c["qty"] for c in colors)
			if qty <= 0:
				errors.append("第 {} 行：请填写外发数量".format(idx))
				continue
			clean.append({
				"production_order": order, "work_process": process, "qty": qty,
				"color_lines": json.dumps(colors, ensure_ascii=False) if colors else None,
				"color_summary": color_summary(colors),
			})
	if not clean and not errors:
		errors.append("请至少填写一行")
	return errors, clean


# 外发单「添加行」：同一款下面按颜色分行，每行 颜色 + 包数（可不填）+ 件数；外发数量 = 各行件数合计
MAX_COLOR_LINES = 30


def color_lines(lines):
	"""[{color_name, package_count, qty}] → (errors, cleaned rows); blank rows dropped."""
	if isinstance(lines, str):
		try:
			lines = json.loads(lines) if lines.strip() else []
		except ValueError:
			return ["分颜色格式不对"], []
	errors, clean = [], []
	for idx, line in enumerate(lines or [], 1):
		if not isinstance(line, dict):
			errors.append("第 {} 行格式不对".format(idx))
			continue
		color = " ".join(str(line.get("color_name") or line.get("color") or "").split())[:60]
		try:
			qty = to_qty(line.get("qty"))
			packages = optional_count(line.get("package_count") or line.get("packages"))
		except ValueError as exc:
			errors.append("第 {} 行：{}".format(idx, exc))
			continue
		if not color and not qty and not packages:
			continue
		if not color:
			errors.append("第 {} 行：请填颜色".format(idx))
		elif qty <= 0:
			errors.append("第 {} 行（{}）：请填件数".format(idx, color))
		else:
			clean.append({"color_name": color, "package_count": packages, "qty": qty})
	if len(clean) > MAX_COLOR_LINES:
		errors.append("一款最多分 {} 行颜色".format(MAX_COLOR_LINES))
	return errors, clean


def color_summary(colors):
	"""红 2包 120件；蓝 60件 — 发货单表格里显示用。"""
	parts = []
	for c in colors or ():
		pk = int(c.get("package_count") or 0)
		parts.append("{} {}{}件".format(c["color_name"], "{}包 ".format(pk) if pk else "", int(c.get("qty") or 0)))
	return "；".join(parts)


def color_totals(colors):
	"""[{color_name, qty}] → {color: qty} (same colour on two rows is summed)."""
	out = {}
	for c in colors or ():
		name = " ".join(str(c.get("color_name") or "").split())
		if name:
			out[name] = out.get(name, 0) + int(c.get("qty") or 0)
	return out


def check_color_receipt(sent_colors, received_before, colors, qty):
	"""分颜色收回：外发单分了颜色就要按颜色收，每个颜色不能超过还欠的件数。

	sent_colors / received_before / colors: {color: qty}.
	"""
	errors = []
	if not sent_colors:
		if colors:
			errors.append("这张外发单没有分颜色，收货不能按颜色填写")
		return errors
	if not colors:
		errors.append("这张外发单分了颜色，请按颜色填写收回件数")
		return errors
	if sum(colors.values()) != qty:
		errors.append("分颜色合计 {} 和收货数量 {} 不一致".format(sum(colors.values()), qty))
	for color, got in colors.items():
		if color not in sent_colors:
			errors.append("这张外发单没有颜色「{}」".format(color))
			continue
		left = sent_colors[color] - (received_before or {}).get(color, 0)
		if got > left:
			errors.append("{} 只欠 {} 件，不能收 {} 件".format(color, max(left, 0), got))
	return errors


# ---------------------------------------------------------------- 分厂
SIGN_BY_LINK = "扫码链接"  # 已停用（v1.3.41），只用于显示旧记录
SIGN_BY_APP = "分厂收货员"


def factory_group_key(stage, group):
	return "{}|{}".format(stage or "", (group or "").strip())


def check_factory_groups(rows, taken=None):
	"""rows: [{stage, work_group}] of one 分厂; taken: {key: other factory name}.

	Returns (errors, clean rows). A 组别 (per 类别) can belong to only one 分厂,
	so a shipment always has exactly one factory that may sign it in the app.
	"""
	taken = taken or {}
	errors, clean, seen = [], [], set()
	for idx, row in enumerate(rows, 1):
		stage = (row.get("stage") or "").strip()
		group = (row.get("work_group") or "").strip()
		if not stage and not group:
			continue
		if not is_valid_group(stage, group):
			errors.append("第 {} 行：{} 不是{}的组别".format(idx, group or "（空）", stage or "（未选类别）"))
			continue
		key = factory_group_key(stage, group)
		if key in seen:
			errors.append("第 {} 行：{} {} 重复".format(idx, stage, group))
			continue
		if key in taken:
			errors.append("第 {} 行：{} {} 已属于分厂 {}".format(idx, stage, group, taken[key]))
			continue
		seen.add(key)
		clean.append({"stage": stage, "work_group": group})
	return errors, clean


def can_factory_sign(status, shipment_key, user_keys):
	"""分厂收货员只能签在途、且组别属于自己分厂的发货单。Returns "" or the reason."""
	if shipment_key not in set(user_keys or ()):
		return "这张发货单不是发给你所在分厂的，不能签收"
	if status == SHIP_SIGNED:
		return "这张发货单已经签收过了"
	if status == SHIP_CANCELLED:
		return "这张发货单已取消"
	if status != SHIP_IN_TRANSIT:
		return "这张发货单还没有确认发货"
	return ""


# ---------------------------------------------------------------- 组别转发
def transfer_lines(lines):
	"""Clean 转发 rows [{dispatch, qty}] → (errors, {dispatch: qty}); blank / zero rows dropped."""
	errors, clean = [], {}
	for idx, line in enumerate(lines or [], 1):
		if not isinstance(line, dict):
			errors.append("第 {} 行格式不对".format(idx))
			continue
		name = str(line.get("dispatch") or "").strip()
		try:
			qty = to_qty(line.get("qty"))
		except ValueError as exc:
			errors.append("第 {} 行：{}".format(idx, exc))
			continue
		if not name or not qty:
			continue
		clean[name] = clean.get(name, 0) + qty
	if not clean and not errors:
		errors.append("请至少填写一行转发数量")
	return errors, clean


def check_transfer(source, qty, user_keys, to_group):
	"""Errors for moving qty of one 外发单 (source: dict with stage, work_group, sign_status, owed_qty, has_cells)."""
	errors = []
	label = source.get("name") or ""
	if factory_group_key(source.get("stage"), source.get("work_group")) not in set(user_keys or ()):
		errors.append("{} 不是你所在分厂组别的货，不能转发".format(label))
		return errors
	if source.get("sign_status") != SHIP_SIGNED:
		errors.append("{} 还没有签收，签收后才能转发".format(label))
	if source.get("has_cells"):
		errors.append("{} 填了分PO细数，暂不支持转发".format(label))
	owed = int(source.get("owed_qty") or 0)
	if qty > owed:
		errors.append("{} 只欠 {} 件，不能转发 {} 件".format(label, max(owed, 0), qty))
	if (to_group or "").strip() == (source.get("work_group") or "").strip():
		errors.append("不能转发给自己的组别")
	return errors


# 收片（国内来片）：一款可以记多条，每条 组别 + 类型 + 颜色（可不填）+ 件数
PIECE_GROUPS = ("JTL", "CN")
PIECE_TYPES = ("织片", "成衣")


def normalize_piece_lines(lines):
	"""[{work_group, piece_type, color_name, qty}] -> cleaned rows in input order.

	Rows left completely blank (no colour, no qty) are dropped; every other row needs
	a valid 组别 / 类型 and 件数 > 0. Same 组别 + 类型 + 颜色 twice is summed into one row.
	"""
	merged = {}
	for index, line in enumerate(lines or (), start=1):
		line = line or {}
		color = (line.get("color_name") or "").strip()
		raw_qty = line.get("qty")
		if not color and raw_qty in (None, ""):
			continue
		group = (line.get("work_group") or "").strip().upper()
		kind = (line.get("piece_type") or "").strip()
		if group not in PIECE_GROUPS:
			raise ValueError("第 {} 条：请选择组别（{}）".format(index, " / ".join(PIECE_GROUPS)))
		if kind not in PIECE_TYPES:
			raise ValueError("第 {} 条：请选择类型（{}）".format(index, " / ".join(PIECE_TYPES)))
		try:
			qty = to_qty(raw_qty)
		except ValueError as exc:
			raise ValueError("第 {} 条：{}".format(index, exc)) from exc
		if qty <= 0:
			raise ValueError("第 {} 条：件数要大于 0".format(index))
		key = (group, kind, color)
		if key in merged:
			merged[key]["qty"] += qty
		else:
			merged[key] = {"work_group": group, "piece_type": kind, "color_name": color, "qty": qty}
	if not merged:
		raise ValueError("请至少填写一条收片记录")
	return list(merged.values())
