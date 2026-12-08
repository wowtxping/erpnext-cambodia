"""Pure Phase 1 business rules for style piece-rate approvals and batch cost locking.

This module intentionally has zero Frappe runtime imports so all pricing,
isolation, workflow, and locking invariants can be unit-tested offline.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Iterable, Mapping

PROCESSES = ("织机", "缝盘", "后整")
BASE_WORK_GROUP_ROWS: tuple[tuple[str, ...], ...] = (
	("A", "S", "C", "2", "3"),
	("1", "4", "6", "9", "11"),
	("12", "13", "16", "18", "19", "21"),
	("8", "10", "15", "20"),
)
LINKING_FINISHING_EXTRA_ROWS: tuple[tuple[str, ...], ...] = (
	("YX", "SX", "JY", "XT", "SF"),
	("SYM", "FX", "YDJ", "YDC", "JN"),
	("JH", "LF", "GL", "GT", "YF"),
)
KNITTING_WORK_GROUP_ROWS: tuple[tuple[str, ...], ...] = (
	("A", "S", "XY", "FX", "DFHD"),
	("FQ", "SYM", "JYF", "XT", "HX"),
	("HT", "HS", "YX", "JH"),
	("GL", "XR", "BL", "ZCZ"),
)
WORK_GROUP_ROWS: tuple[tuple[str, ...], ...] = (
	("A", "S", "C", "2", "3"),
	("1", "4", "6", "9", "11"),
	("12", "13", "16", "18", "19", "21"),
	("8", "10", "15", "20"),
	("YX", "SX", "JY", "XT", "SF"),
	("SYM", "FX", "YDJ", "YDC", "JN"),
	("JH", "LF", "GL", "GT", "YF"),
	("XY", "DFHD", "FQ", "JYF", "HX"),
	("HT", "HS", "XR", "BL", "ZCZ"),
)
WORK_GROUPS: tuple[str, ...] = tuple(g for row in WORK_GROUP_ROWS for g in row)
WORK_MODES = WORK_GROUPS
LINKING_RATE_UOM = "打（12件）"
RATE_UOMS = ("件", "片", "道", LINKING_RATE_UOM)
ALLOWED_CURRENCIES = ("USD",)

# Combined 上袖+埋夹 option shown ahead of the split B/C rows. It is flagged
# special so an unpriced combined row is dropped from the manager's submitted view.
COMBINED_LINKING_CODE = "B/C"
COMBINED_LINKING_LABEL = "B/C-上袖/埋夹"

LINKING_MAIN_ITEMS: tuple[tuple[str, str, bool], ...] = (
	("A1", "A1-锁眼", False),
	("A2", "A2-对膊", False),
	(COMBINED_LINKING_CODE, COMBINED_LINKING_LABEL, True),
	("B", "B-上袖", False),
	("C", "C-埋夹", False),
	("D1", "D1-胸贴", True),
	("D2", "D2-上领", True),
	("D3", "D3-口袋", True),
	("D4", "D4-埋咀", True),
	("E", "E-查缝", False),
)

# Ordered by work code so every numbered variant sits next to its base operation.
LINKING_TIAOZHUANG_ITEMS: tuple[tuple[str, str, bool], ...] = (
	("D4", "D4-拆下栏", False),
	("E2", "E2-查挑", False),
	("F", "F-挑撞", False),
	("F1", "F1-钩线头", False),
	("G", "G-挑咀", False),
	("G1", "G1-加针", False),
	("G2", "G2-挑贴", False),
	("H", "H-照灯", False),
	("H2", "H2-照灯", False),
	("I", "I-补衣", False),
)

LINKING_SPECIAL_CODES = {"B/C", "D1", "D2", "D3", "D4"}

STATE_DRAFT = "草稿"
STATE_SUBMITTED = "已提交"
STATE_APPROVED = "已批准"
STATE_REJECTED = "已退回"
WORKFLOW_STATES = (STATE_DRAFT, STATE_SUBMITTED, STATE_APPROVED, STATE_REJECTED)

SUPERVISOR_ROLE_PROCESS = {
	"Piece Rate Knitting Supervisor": "织机",
	"Piece Rate Linking Supervisor": "缝盘",
	"Piece Rate Finishing Supervisor": "后整",
}
MANAGER_ROLE = "Piece Rate Manager"
COST_ROLE = "Piece Rate Cost User"
REQUESTER_ROLE = "Piece Rate Requester"

LOCKED_RATE_SPEC_FIELDS = (
	"production_order",
	"factory",
	"customer",
	"style_no",
	"stage_process",
	"work_mode",
	"supplier",
	"rate_uom",
	"currency",
	"linking_premium",
	"unit_price",
	"ie_minutes",
	"effective_date",
	"remarks",
	"front_photo",
	"back_photo",
	"supervisor_signature",
)


class DomainValidationError(ValueError):
	"""Raised when business invariants fail."""


class DomainPermissionError(PermissionError):
	"""Raised when role/department/self-approval rules fail."""


def normalize_text(value: Any) -> str:
	return str(value).strip() if value is not None else ""


def work_group_rows_for_process(stage_process: Any) -> tuple[tuple[str, ...], ...]:
	"""Return work group rows for stage_process (knitting 18-group set; linking/finishing 35-group set)."""
	if normalize_text(stage_process) == "织机":
		return KNITTING_WORK_GROUP_ROWS
	return BASE_WORK_GROUP_ROWS + LINKING_FINISHING_EXTRA_ROWS


def normalize_date(value: Any) -> date | None:
	if value is None or value == "":
		return None
	if isinstance(value, datetime):
		return value.date()
	if isinstance(value, date):
		return value
	text = str(value).strip()
	if not text:
		return None
	return date.fromisoformat(text[:10])


def allowed_processes_for_roles(roles: Iterable[str]) -> set[str]:
	role_set = set(roles or ())
	if "System Manager" in role_set:
		return set(PROCESSES)
	return {
		proc for role, proc in SUPERVISOR_ROLE_PROCESS.items() if role in role_set
	}


def can_read_all_processes(roles: Iterable[str]) -> bool:
	role_set = set(roles or ())
	return bool(role_set & {"System Manager", MANAGER_ROLE, COST_ROLE})


def is_admin_or_manager(user: str, roles: Iterable[str]) -> bool:
	role_set = set(roles or ())
	return user == "Administrator" or bool(role_set & {"System Manager", MANAGER_ROLE})


def can_view_rate_approval(
	user: str,
	roles: Iterable[str],
	doc: Mapping[str, Any],
	*,
	shared_style_processes: Iterable[tuple[str, str]] | None = None,
) -> bool:
	"""Supervisors see their own approvals plus peers' submitted/approved approvals for (style_no, stage_process) they also submitted."""
	role_set = set(roles or ())
	if is_admin_or_manager(user, role_set):
		return True

	owner = normalize_text(doc.get("owner"))
	submitted_by = normalize_text(doc.get("submitted_by"))
	proc = normalize_text(doc.get("stage_process"))
	style_no = normalize_text(doc.get("style_no"))
	state = normalize_text(doc.get("workflow_state"))
	docstatus = int(doc.get("docstatus") or 0)
	allowed_procs = allowed_processes_for_roles(role_set)

	shared_pairs = {
		(normalize_text(s), normalize_text(p))
		for s, p in (shared_style_processes or ())
	}
	is_own = user in {owner, submitted_by}
	is_peer_shared = (
		bool(style_no)
		and bool(proc)
		and docstatus != 2
		and state in (STATE_SUBMITTED, STATE_APPROVED)
		and (style_no, proc) in shared_pairs
	)

	if REQUESTER_ROLE in role_set:
		return is_own or is_peer_shared

	if proc and proc in allowed_procs and (is_own or is_peer_shared):
		return True

	if COST_ROLE in role_set:
		if docstatus == 1 and state == STATE_APPROVED:
			return True

	return False


def approval_work_groups(value: Any) -> tuple[str, ...]:
	"""Read both historical single-group values and comma-separated approvals."""
	return tuple(dict.fromkeys(group for part in normalize_text(value).split(",") if (group := part.strip())))


def normalize_approval_work_groups(value: Any, stage_process: Any = None) -> str:
	"""Normalize a comma-separated group list; with stage_process, only that process's groups are allowed."""
	groups = set(approval_work_groups(value))
	if not groups or groups.difference(WORK_GROUPS):
		raise DomainValidationError(f"请选择有效组别：{' / '.join(WORK_GROUPS)}")
	if normalize_text(stage_process):
		allowed = {g for row in work_group_rows_for_process(stage_process) for g in row}
		invalid = [g for g in WORK_GROUPS if g in groups and g not in allowed]
		if invalid:
			raise DomainValidationError(
				f"工序「{normalize_text(stage_process)}」不包含以下组别：{'、'.join(invalid)}"
			)
	return ",".join(group for group in WORK_GROUPS if group in groups)


def scope_key(
	factory: Any,
	customer: Any,
	style_no: Any,
	process: Any,
	work_mode: Any,
	supplier: Any = None,
) -> tuple[str, str, str, str, str, str]:
	mode = normalize_text(work_mode)
	sup = normalize_text(supplier) if mode == "外发" else ""
	return (
		normalize_text(factory),
		normalize_text(customer),
		normalize_text(style_no),
		normalize_text(process),
		mode,
		sup,
	)


def approval_rate_scopes(approval: Mapping[str, Any]) -> set[tuple[str, str, str, str, str, str]]:
	return {
		scope_key(approval.get("factory"), approval.get("customer"), approval.get("style_no"),
			approval.get("stage_process"), group, approval.get("supplier"))
		for group in approval_work_groups(approval.get("work_mode"))
	}


def duplicate_rate_key(
	factory: Any,
	customer: Any,
	style_no: Any,
	process: Any,
	work_mode: Any,
	supplier: Any,
	effective_date: Any,
) -> tuple[str, str, str, str, str, str, str]:
	eff = normalize_date(effective_date)
	return (*scope_key(factory, customer, style_no, process, work_mode, supplier), eff.isoformat() if eff else "")


def _parse_decimal(raw_value: Any, label: str) -> Decimal:
	try:
		if raw_value in (None, ""):
			return Decimal("0")
		return Decimal(str(raw_value))
	except Exception as exc:
		raise DomainValidationError(f"{label}格式无效") from exc


def _row_get(row: Any, key: str, default: Any = None) -> Any:
	if isinstance(row, Mapping):
		return row.get(key, default)
	return getattr(row, key, default)


def _normalize_subitem_rows(
	spec: tuple[tuple[str, str, bool], ...],
	existing_rows: Iterable[Any] | None = None,
	*,
	include_empty_special: bool = True,
) -> list[dict[str, Any]]:
	by_code: dict[str, Any] = {}
	by_name: dict[str, Any] = {}
	for row in existing_rows or ():
		code = normalize_text(_row_get(row, "item_code"))
		name = normalize_text(_row_get(row, "sub_process"))
		if code and code not in by_code:
			by_code[code] = row
		if name and name not in by_name:
			by_name[name] = row

	result: list[dict[str, Any]] = []
	for code, sub_name, is_special in spec:
		matched = by_code.get(code) or by_name.get(sub_name)
		raw_price = _row_get(matched, "unit_price") if matched is not None else None
		price = _parse_decimal(raw_price, f"{sub_name}单价")
		if price < 0:
			raise DomainValidationError(f"{sub_name}单价不能为负数")
		remarks = normalize_text(_row_get(matched, "remarks")) if matched is not None else ""
		if is_special and not include_empty_special and price <= 0:
			continue
		result.append(
			{
				"item_code": code,
				"sub_process": sub_name,
				"is_special": 1 if is_special else 0,
				"unit_price": float(price.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)) if price > 0 else 0.0,
				"remarks": remarks,
			}
		)
	return result


def default_linking_rows(
	existing_rows: Iterable[Any] | None = None, *, include_empty_special: bool = True
) -> list[dict[str, Any]]:
	"""Return canonical 缝盘列表 rows in fixed order, preserving existing prices."""
	return _normalize_subitem_rows(
		LINKING_MAIN_ITEMS, existing_rows, include_empty_special=include_empty_special
	)


def default_tiaozhuang_rows(existing_rows: Iterable[Any] | None = None) -> list[dict[str, Any]]:
	"""Return canonical 挑撞列表 rows in fixed order, preserving existing prices."""
	return _normalize_subitem_rows(
		LINKING_TIAOZHUANG_ITEMS, existing_rows, include_empty_special=True
	)


def normalize_linking_premium(raw_value: Any) -> float:
	"""Validate optional 缝盘溢价 and round to 4 decimals (0.0 when blank/zero)."""
	premium = _parse_decimal(raw_value, "缝盘溢价")
	if premium < 0:
		raise DomainValidationError("缝盘溢价不能为负数")
	if premium <= 0:
		return 0.0
	return float(premium.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))


def compute_linking_total_price(
	linking_rows: Iterable[Any] | None,
	tiaozhuang_rows: Iterable[Any] | None,
	linking_premium: Any = 0,
) -> float:
	"""Sum positive sub-process prices across 缝盘列表 and 挑撞列表 plus optional linking premium."""
	total = Decimal("0")
	for row in (*(linking_rows or ()), *(tiaozhuang_rows or ())):
		price = _parse_decimal(_row_get(row, "unit_price"), "细项单价")
		if price > 0:
			total += price
	premium = _parse_decimal(linking_premium, "缝盘溢价")
	if premium < 0:
		raise DomainValidationError("缝盘溢价不能为负数")
	if premium > 0:
		total += premium
	return float(total.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))


def validate_linking_subitems(
	linking_rows: Iterable[Any] | None,
	tiaozhuang_rows: Iterable[Any] | None,
	*,
	require_all_ordinary: bool,
) -> None:
	"""Validate 缝盘/挑撞 breakdown items; ordinary items require >0 price on submission."""
	main_spec = {code: (sub_name, is_special) for code, sub_name, is_special in LINKING_MAIN_ITEMS}
	tz_spec = {code: (sub_name, is_special) for code, sub_name, is_special in LINKING_TIAOZHUANG_ITEMS}

	def _index_group(rows: Iterable[Any] | None, spec_map: dict[str, tuple[str, bool]], group_label: str) -> dict[str, Decimal]:
		prices: dict[str, Decimal] = {}
		for row in rows or ():
			code = normalize_text(_row_get(row, "item_code"))
			sub_name = normalize_text(_row_get(row, "sub_process"))
			if code not in spec_map:
				raise DomainValidationError(f"{group_label}存在未定义细项：{sub_name or code}")
			if code in prices:
				raise DomainValidationError(f"{group_label}存在重复细项：{spec_map[code][0]}")
			price = _parse_decimal(_row_get(row, "unit_price"), f"{spec_map[code][0]}单价")
			if price < 0:
				raise DomainValidationError(f"{spec_map[code][0]}单价不能小于 0")
			prices[code] = price
		return prices

	main_prices = _index_group(linking_rows, main_spec, "缝盘列表")
	tz_prices = _index_group(tiaozhuang_rows, tz_spec, "挑撞列表")

	combined_price = main_prices.get(COMBINED_LINKING_CODE, Decimal("0"))
	if combined_price and any(main_prices.get(code) for code in ("B", "C")):
		raise DomainValidationError(
			"B/C-上袖/埋夹 与 B-上袖、C-埋夹 不能同时计价，"
			"请先清零 B/C-上袖/埋夹的合并价，再分别填写 B-上袖、C-埋夹的单价"
		)

	if require_all_ordinary:
		missing: list[str] = []
		for code, sub_name, is_special in LINKING_MAIN_ITEMS:
			if combined_price and code in ("B", "C"):
				continue
			if not is_special and main_prices.get(code, Decimal("0")) <= 0:
				missing.append(sub_name)
		for code, sub_name, is_special in LINKING_TIAOZHUANG_ITEMS:
			if not is_special and tz_prices.get(code, Decimal("0")) <= 0:
				missing.append(sub_name)
		if missing:
			raise DomainValidationError(
				"缝盘普通工序必须填写大于 0 的单价才能提交，以下项未填写：" + "、".join(missing)
			)


def validate_rate_approval_fields(doc: Mapping[str, Any]) -> None:
	"""Validate mandatory fields and Phase 1 pilot scope constraints."""
	if not normalize_text(doc.get("production_order")):
		raise DomainValidationError("生产单不能为空")
	if not normalize_text(doc.get("style_no")):
		raise DomainValidationError("客人款号不能为空，请先完善生产单款号")

	process = normalize_text(doc.get("stage_process"))
	if process not in PROCESSES:
		raise DomainValidationError(f"工序必须为 {' / '.join(PROCESSES)}")

	normalize_approval_work_groups(doc.get("work_mode"))

	rate_uom = normalize_text(doc.get("rate_uom"))
	if process == "缝盘":
		if rate_uom != LINKING_RATE_UOM:
			raise DomainValidationError(f"缝盘单价的计价单位必须为「{LINKING_RATE_UOM}」")
	elif rate_uom not in RATE_UOMS:
		raise DomainValidationError(f"计价单位必须为 {' / '.join(RATE_UOMS)}")

	currency = normalize_text(doc.get("currency")).upper()
	if currency not in ALLOWED_CURRENCIES:
		raise DomainValidationError(f"第一阶段试测版仅支持币种：{' / '.join(ALLOWED_CURRENCIES)}")

	price = _parse_decimal(doc.get("unit_price"), "单价")
	if process == "缝盘":
		if price < 0:
			raise DomainValidationError("缝盘合计单价不能小于 0")
		normalize_linking_premium(doc.get("linking_premium"))
		validate_linking_subitems(
			doc.get("linking_items") or (),
			doc.get("tiaozhuang_items") or (),
			require_all_ordinary=False,
		)
	else:
		if price < 0:
			raise DomainValidationError("单价不能小于 0")

	if parse_ie_minutes(doc.get("ie_minutes")) < 0:
		raise DomainValidationError("IE时间不能小于 0")

	if normalize_date(doc.get("effective_date")) is None:
		raise DomainValidationError("生效日期不能为空")


def parse_ie_minutes(value: Any) -> Decimal:
	"""IE standard minutes per piece; blank counts as 0."""
	return _parse_decimal(value, "IE时间")


def _subitems_snapshot(rows: Iterable[Any] | None) -> list[tuple[str, str, int, Decimal, str]]:
	snapshot: list[tuple[str, str, int, Decimal, str]] = []
	for row in rows or ():
		price = _parse_decimal(_row_get(row, "unit_price"), "细项单价").quantize(Decimal("0.0001"))
		snapshot.append(
			(
				normalize_text(_row_get(row, "item_code")),
				normalize_text(_row_get(row, "sub_process")),
				1 if int(_row_get(row, "is_special") or 0) else 0,
				price,
				normalize_text(_row_get(row, "remarks")),
			)
		)
	return snapshot


def _field_equal(field: str, a: Any, b: Any) -> bool:
	if field in ("unit_price", "linking_premium", "ie_minutes"):
		da = Decimal(str(a if a not in (None, "") else "0")).quantize(Decimal("0.0001"))
		db = Decimal(str(b if b not in (None, "") else "0")).quantize(Decimal("0.0001"))
		return da == db
	if field == "effective_date":
		return normalize_date(a) == normalize_date(b)
	return normalize_text(a) == normalize_text(b)


def validate_pending_edit_immutability(
	prev_doc: Mapping[str, Any], curr_doc: Mapping[str, Any]
) -> None:
	"""Managers may enter rejection reason or manager signature while submitted, never alter price/supervisor signature."""
	changed = [
		field
		for field in LOCKED_RATE_SPEC_FIELDS
		if not _field_equal(field, prev_doc.get(field), curr_doc.get(field))
	]
	if _subitems_snapshot(prev_doc.get("linking_items")) != _subitems_snapshot(curr_doc.get("linking_items")):
		changed.append("linking_items")
	if _subitems_snapshot(prev_doc.get("tiaozhuang_items")) != _subitems_snapshot(curr_doc.get("tiaozhuang_items")):
		changed.append("tiaozhuang_items")
	if changed:
		raise DomainValidationError(
			"已提交状态下禁止直接修改单价、业务字段、细项报价或主管签字（"
			+ ", ".join(changed)
			+ "），请填写退回原因后退回主管修改"
		)


def validate_workflow_transition(
	*,
	user: str,
	roles: Iterable[str],
	prev_state: str | None,
	next_state: str,
	prev_doc: Mapping[str, Any] | None,
	curr_doc: Mapping[str, Any],
) -> None:
	"""Enforce department isolation, manager non-self-approval, and rejection reasons."""
	role_set = set(roles or ())
	is_admin = user == "Administrator"
	is_sys_mgr = "System Manager" in role_set
	is_manager = is_admin or is_sys_mgr or MANAGER_ROLE in role_set
	all_procs = is_admin or REQUESTER_ROLE in role_set
	allowed_procs = set(PROCESSES) if all_procs else allowed_processes_for_roles(role_set)

	curr_proc = normalize_text(curr_doc.get("stage_process"))
	prev_proc = normalize_text(prev_doc.get("stage_process")) if prev_doc else curr_proc

	# New document must enter as draft.
	if prev_doc is None:
		if next_state != STATE_DRAFT:
			raise DomainPermissionError("新建单价审批单必须从「草稿」状态开始")
		if not all_procs and curr_proc not in allowed_procs:
			raise DomainPermissionError(f"无权提报「{curr_proc}」工序单价，主管只能提报本部门单价")
		return

	if prev_state == STATE_APPROVED:
		raise DomainValidationError("已批准的历史版本不可修改")

	if prev_state == STATE_SUBMITTED:
		if next_state not in (STATE_SUBMITTED, STATE_APPROVED, STATE_REJECTED):
			raise DomainPermissionError(f"不允许从「{prev_state}」流转到「{next_state}」")
		if not is_manager:
			raise DomainPermissionError("已提交状态下仅计件审批经理可审批或退回")
		validate_pending_edit_immutability(prev_doc, curr_doc)

		if next_state == STATE_APPROVED:
			if not normalize_text(curr_doc.get("supervisor_signature")):
				raise DomainValidationError("缺少主管签字，不能批准")
			if not normalize_text(curr_doc.get("manager_signature")):
				raise DomainValidationError("经理批准前必须先签字")
			if curr_proc == "缝盘" and (curr_doc.get("linking_items") or curr_doc.get("tiaozhuang_items")):
				validate_linking_subitems(
					curr_doc.get("linking_items") or (),
					curr_doc.get("tiaozhuang_items") or (),
					require_all_ordinary=False,
				)
		elif next_state == STATE_REJECTED:
			if not normalize_text(curr_doc.get("rejection_reason")):
				raise DomainValidationError("退回时必须填写退回原因")
		return

	# prev_state in (STATE_DRAFT, STATE_REJECTED)
	if next_state not in (prev_state, STATE_SUBMITTED):
		raise DomainPermissionError(f"不允许从「{prev_state}」直接流转到「{next_state}」")
	if not all_procs:
		if prev_proc not in allowed_procs or curr_proc not in allowed_procs:
			raise DomainPermissionError(f"无权修改或送审「{curr_proc}」工序单价，主管只能提报本部门单价")
	if next_state == STATE_SUBMITTED:
		if not normalize_text(curr_doc.get("front_photo")) or not normalize_text(curr_doc.get("back_photo")):
			raise DomainValidationError("提交审批前必须拍摄并上传样衣「前幅照片」和「后幅照片」")
		if parse_ie_minutes(curr_doc.get("ie_minutes")) <= 0:
			raise DomainValidationError("提交审批前必须填写 IE时间（标准分钟/件），且须大于 0")
		if curr_proc == "缝盘":
			validate_linking_subitems(
				curr_doc.get("linking_items") or (),
				curr_doc.get("tiaozhuang_items") or (),
				require_all_ordinary=False,
			)
		if not normalize_text(curr_doc.get("supervisor_signature")):
			raise DomainValidationError("主管提交审批前必须先签字")


def select_effective_rate(
	candidates: Iterable[Mapping[str, Any]],
	*,
	factory: Any,
	customer: Any,
	style_no: Any,
	process: Any,
	work_mode: Any,
	supplier: Any,
	pricing_date: Any,
) -> Mapping[str, Any] | None:
	"""Pick the newest approved rate effective on or before pricing_date for exact scope."""
	target_date = normalize_date(pricing_date)
	if target_date is None:
		raise DomainValidationError("取价日期不能为空")

	mode = normalize_text(work_mode)
	sup = normalize_text(supplier)

	target_scope = scope_key(factory, customer, style_no, process, mode, sup)

	eligible: list[tuple[tuple[date, int, str, str, str], Mapping[str, Any]]] = []
	for row in candidates:
		if int(row.get("docstatus") or 0) != 1:
			continue
		if normalize_text(row.get("workflow_state")) != STATE_APPROVED:
			continue
		# Approvals may be filed without a price (temporary 2026-11-30 rule). An
		# unpriced version must not shadow an older priced one for costing.
		try:
			if Decimal(str(row.get("unit_price") or 0)) <= 0:
				continue
		except Exception:
			continue
		if target_scope not in approval_rate_scopes(row):
			continue
		eff = normalize_date(row.get("effective_date"))
		if eff is None or eff > target_date:
			continue
		sort_key = (
			eff,
			int(row.get("version_no") or 0),
			normalize_text(row.get("approved_on")),
			normalize_text(row.get("creation")),
			normalize_text(row.get("name")),
		)
		eligible.append((sort_key, row))

	if not eligible:
		return None
	eligible.sort(key=lambda item: item[0], reverse=True)
	return eligible[0][1]


# planned_qty on Production Piece Cost is counted in garments (pieces): it is
# checked against the production order qty. A rate priced per dozen therefore
# has to be divided by 12. Set this to False if planned_qty is ever entered in
# the rate's own unit (dozens) instead.
PLANNED_QTY_IN_PIECES = True
RATE_UOM_PIECES = {LINKING_RATE_UOM: 12}


def pieces_per_rate_unit(rate_uom: Any) -> int:
	"""How many planned pieces one rate unit covers (12 for per-dozen rates)."""
	if not PLANNED_QTY_IN_PIECES:
		return 1
	return RATE_UOM_PIECES.get(normalize_text(rate_uom), 1)


def compute_estimated_fee(planned_qty: Any, unit_price: Any, rate_uom: Any = None) -> float:
	"""Calculate planned_qty * unit_price / pieces-per-unit, Decimal half-up to 2 decimals."""
	try:
		qty = Decimal(str(planned_qty if planned_qty not in (None, "") else "0"))
		price = Decimal(str(unit_price if unit_price not in (None, "") else "0"))
	except Exception as exc:
		raise DomainValidationError("数量或单价格式无效") from exc
	if qty <= 0:
		raise DomainValidationError("计划计价数量必须大于 0")
	if price <= 0:
		raise DomainValidationError("锁定单价必须大于 0")
	fee = (qty * price / Decimal(pieces_per_rate_unit(rate_uom))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
	return float(fee)
