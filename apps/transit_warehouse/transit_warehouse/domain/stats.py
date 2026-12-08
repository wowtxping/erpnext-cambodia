"""中转仓数据看板：把外发单 / 收货单变成「事实行」，再按任意维度（组别 / 款号 / 工序 …）汇总。

不依赖 Frappe，方便离线测试。两个统计口径：

- 按外发批次（batch）：选定日期内**发出**的外发单，看它们现在的 发 / 在途 / 收 / 欠。
  发 = 外发数 − 转给别的组别的数（和首页一样，发 = 收 + 欠，转发不重复算）。
- 按发生日期（flow）：选定日期内**发生**的数量：发出（含别的组别转入）、转出、收回，
  期间增欠 = 发出 − 转出 − 收回。适合看「本周发了多少、收回多少」。
"""

from transit_warehouse.domain import rules

MODE_BATCH = "batch"
MODE_FLOW = "flow"
MODES = (MODE_BATCH, MODE_FLOW)

# 可选的汇总维度（顺序 = 选择器里的顺序）
DIMENSIONS = (
	("work_group", "组别"),
	("style", "款号"),
	("work_process", "工序"),
	("stage", "类别"),
	("customer", "客户"),
	("day", "日期"),
	("month", "月份"),
)
DIM_KEYS = tuple(k for k, _ in DIMENSIONS)
DIM_LABELS = dict(DIMENSIONS)
DEFAULT_DIMS = ("work_group", "style", "work_process")
MAX_DIMS = 3

MEASURES = ("count", "sent", "transit", "received", "transferred", "owed")
BLANK = "（空）"

KIND_DISPATCH = "外发"
KIND_TRANSFER_OUT = "转出"
KIND_RECEIPT = "收回"


def clean_dims(dims):
	"""Valid, unique, at most MAX_DIMS; empty → DEFAULT_DIMS."""
	out = []
	for d in dims or []:
		d = str(d or "").strip()
		if d in DIM_KEYS and d not in out:
			out.append(d)
	return out[:MAX_DIMS] or list(DEFAULT_DIMS)


def clean_mode(mode):
	return mode if mode in MODES else MODE_BATCH


def _int(v):
	try:
		return int(v or 0)
	except (TypeError, ValueError):
		return 0


def _day(raw):
	return str(raw or "")[:10]


def _base(row, **extra):
	style = (row.get("style_no") or row.get("production_order") or "").strip()
	day = extra.pop("day", "")
	fact = {
		"stage": row.get("stage") or "",
		"work_group": (row.get("work_group") or "").strip(),
		"style": style,
		"production_order": row.get("production_order") or "",
		"work_process": row.get("work_process") or "",
		"customer": (row.get("customer") or "").strip(),
		"day": day,
		"month": day[:7],
	}
	for m in MEASURES:
		fact[m] = 0
	fact.update(extra)
	return fact


def text_match(row, text):
	text = (text or "").strip().casefold()
	if not text:
		return True
	return any(text in (row.get(f) or "").casefold() for f in ("style_no", "production_order", "style"))


def batch_facts(dispatches, status=rules.FILTER_ALL):
	"""One fact per 外发单 (already limited to the date range by the caller)."""
	facts = []
	for r in dispatches:
		owed = max(_int(r.get("owed_qty")), 0)
		if status == rules.FILTER_OPEN and owed <= 0:
			continue
		if status == rules.FILTER_DONE and owed > 0:
			continue
		moved = _int(r.get("transferred_qty"))
		facts.append(_base(
			r, day=_day(r.get("dispatch_time")), kind=KIND_DISPATCH, ref=r.get("name") or "",
			time=str(r.get("dispatch_time") or ""), from_group=r.get("from_group") or "",
			sign_status=r.get("sign_status") or "",
			count=1, sent=_int(r.get("qty")) - moved, received=_int(r.get("received_qty")), transferred=moved,
			owed=owed, transit=owed if r.get("sign_status") == rules.SHIP_IN_TRANSIT else 0,
		))
	return facts


def flow_facts(dispatches, receipts):
	"""Events inside the date range (caller filters by dispatch_time / receipt_time).

	dispatches: 外发单 sent in range — 发出 to their 组别; a transfer (source_dispatch / from_group set)
	also counts as 转出 for from_group.  receipts: 收货单 in range — 收回.
	"""
	facts = []
	for r in dispatches:
		day = _day(r.get("dispatch_time"))
		qty = _int(r.get("qty"))
		common = dict(day=day, ref=r.get("name") or "", time=str(r.get("dispatch_time") or ""),
			from_group=r.get("from_group") or "", sign_status=r.get("sign_status") or "")
		facts.append(_base(r, kind=KIND_DISPATCH, count=1, sent=qty,
			transit=qty if r.get("sign_status") == rules.SHIP_IN_TRANSIT else 0, **common))
		if r.get("from_group"):
			out = _base(dict(r, work_group=r.get("from_group")), kind=KIND_TRANSFER_OUT, transferred=qty, **common)
			out["to_group"] = (r.get("work_group") or "").strip()
			facts.append(out)
	for r in receipts:
		facts.append(_base(
			r, day=_day(r.get("receipt_time")), kind=KIND_RECEIPT, ref=r.get("name") or "",
			time=str(r.get("receipt_time") or ""), dispatch=r.get("dispatch") or "", received=_int(r.get("qty")),
		))
	return facts


def in_scope(fact, keys):
	"""keys = None (staff: everything) or a set of '类别|组别' a 分厂收货员 owns."""
	if keys is None:
		return True
	return rules.factory_group_key(fact.get("stage"), fact.get("work_group")) in keys


def filter_facts(facts, stages=None, work_groups=None, processes=None, text="", keys=None):
	stages, work_groups, processes = set(stages or []), set(work_groups or []), set(processes or [])
	out = []
	for f in facts:
		if stages and f["stage"] not in stages:
			continue
		if work_groups and f["work_group"] not in work_groups:
			continue
		if processes and f["work_process"] not in processes:
			continue
		if not text_match(f, text):
			continue
		if not in_scope(f, keys):
			continue
		out.append(f)
	return out


def totals(facts):
	t = {m: 0 for m in MEASURES}
	for f in facts:
		for m in MEASURES:
			t[m] += f.get(m) or 0
	# 期间增欠（按发生日期口径）；批次口径下等于 0 + 欠，不用
	t["delta"] = t["sent"] - t["transferred"] - t["received"]
	base = t["sent"]
	t["rate"] = round(t["received"] * 100.0 / base, 1) if base > 0 else None
	return t


def _sorter(dim, process_order, mode):
	if dim == "stage":
		idx = {s: i for i, s in enumerate(rules.STAGES)}
		return lambda key, t: (idx.get(key, 99), key)
	if dim == "work_group":
		# key = "缝盘 · C"：先按类别，再按组别选择器顺序
		stage_idx = {s: i for i, s in enumerate(rules.STAGES)}

		def by_group(key, t):
			stage, _, group = key.partition(GROUP_SEP)
			order = rules.group_order(stage) if stage in rules.STAGES else []
			return (stage_idx.get(stage, 99), order.index(group) if group in order else 9999, key)
		return by_group
	if dim == "work_process":
		idx = {p: i for i, p in enumerate(process_order or [])}
		return lambda key, t: (idx.get(key, 9999), key)
	if dim in ("day", "month"):
		# 新的在上面
		return lambda key, t: tuple(-ord(c) for c in key)
	# 款号 / 客户：数量大的在上面
	main = "owed" if mode == MODE_BATCH else "sent"
	return lambda key, t: (-t[main], -t["sent"], key)


GROUP_SEP = " · "


def dim_value(fact, dim):
	"""组别 always carries its 类别: 织机 A and 缝盘 A are different groups."""
	if dim == "work_group":
		group = fact.get("work_group") or ""
		return (fact.get("stage") or "") + GROUP_SEP + group if group else ""
	return fact.get(dim) or ""


def day_rows(facts):
	"""Per-date totals, oldest first (先后): what a leaf row expands into."""
	buckets = {}
	for f in facts:
		buckets.setdefault(f.get("day") or "", []).append(f)
	return [dict(totals(buckets[d]), day=d) for d in sorted(buckets)]


def build_tree(facts, dims, mode=MODE_BATCH, process_order=None, path=None, with_days=True):
	"""Nested nodes: {dim, key, label, path, totals, children, days}.

	Leaves have children = [] and, unless 日期 is already a dimension, days = per-date totals
	(each 外发 date of that 款 / 工序, so several dispatches of one style can be told apart).
	"""
	if not dims:
		return []
	dim, rest = dims[0], dims[1:]
	buckets = {}
	for f in facts:
		buckets.setdefault(dim_value(f, dim), []).append(f)
	path = dict(path or {})
	sort_key = _sorter(dim, process_order, mode)
	nodes = []
	for key, items in buckets.items():
		node_path = dict(path, **{dim: key})
		t = totals(items)
		node = {
			"dim": dim, "key": key, "label": key or BLANK, "path": node_path, "totals": t,
			"children": build_tree(items, rest, mode, process_order, node_path, with_days),
		}
		if not rest and with_days and "day" not in node_path:
			node["days"] = day_rows(items)
		nodes.append(node)
	nodes.sort(key=lambda n: sort_key(n["key"], n["totals"]))
	return nodes


def all_days(facts):
	"""Distinct dates in the result, oldest first — the page colours dates by this order."""
	return sorted({f.get("day") for f in facts if f.get("day")})


def stage_totals(facts):
	return [dict(totals([f for f in facts if f["stage"] == s]), stage=s) for s in rules.STAGES]


def top_groups(facts, mode=MODE_BATCH, limit=12):
	"""组别 ranked by 欠 (batch) or 发出 (flow) — for the bar list."""
	buckets = {}
	for f in facts:
		buckets.setdefault((f["stage"], f["work_group"]), []).append(f)
	main = "owed" if mode == MODE_BATCH else "sent"
	rows = []
	for (stage, group), items in buckets.items():
		t = totals(items)
		if t[main] <= 0:
			continue
		rows.append(dict(t, stage=stage, work_group=group or BLANK, value=t[main]))
	rows.sort(key=lambda r: (-r["value"], r["stage"], r["work_group"]))
	return rows[:limit]


def match_path(facts, path):
	path = path or {}
	return [f for f in facts if all(dim_value(f, d) == (v or "") for d, v in path.items() if d in DIM_KEYS)]


def flatten(nodes, dims, depth=0):
	"""Rows for export: one per node, dims filled up to its level; subtotals before children."""
	rows = []
	for n in nodes:
		cells = [n["path"].get(d, "") or (BLANK if d in n["path"] else "") for d in dims]
		rows.append({"depth": depth, "cells": cells, "totals": n["totals"], "leaf": not n["children"]})
		rows.extend(flatten(n["children"], dims, depth + 1))
	return rows


def columns(mode, receiver=False):
	"""(measure, header) shown in table / export, in order."""
	if mode == MODE_FLOW:
		if receiver:
			return [("count", "单数"), ("sent", "收到（含转入）"), ("transferred", "转给别组"), ("received", "交还"),
				("delta", "期间增欠")]
		return [("count", "单数"), ("sent", "发出（含转入）"), ("transferred", "转出"), ("received", "收回"),
			("delta", "期间增欠")]
	if receiver:
		return [("count", "单数"), ("sent", "发给我们"), ("transit", "在途未签"), ("received", "已交还"),
			("owed", "还欠"), ("rate", "交还率%")]
	return [("count", "单数"), ("sent", "发"), ("transit", "在途"), ("received", "收"), ("owed", "欠"),
		("transferred", "转出"), ("rate", "收回率%")]
