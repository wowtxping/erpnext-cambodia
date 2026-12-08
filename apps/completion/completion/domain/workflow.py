"""Pure Python domain workflow rules for 8-department Completion Orders."""

from __future__ import annotations

from copy import deepcopy

DEPARTMENTS = ("织机", "查片", "缝挑", "洗水", "车唛", "烫衣", "查补", "包装")
PACKING_DEPARTMENT = "包装"

# 部门手动填写的「发出数」：织机 = 发织数，缝挑（缝盘）= 发缝数。仅作记录，不参与欠数对比。
ISSUED_QTY_LABELS = {"织机": "发织数", "缝挑": "发缝数"}

WORK_GROUP_ROWS = (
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
VALID_WORK_GROUPS = tuple(group for row in WORK_GROUP_ROWS for group in row)
DEFAULT_WORK_GROUP = "A"

DEPT_SUPERVISOR_ROLES = {
	"织机": "Completion Knitting Supervisor",
	"查片": "Completion Panel Check Supervisor",
	"缝挑": "Completion Linking Supervisor",
	"洗水": "Completion Washing Supervisor",
	"车唛": "Completion Label Supervisor",
	"查补": "Completion Mending Supervisor",
	"烫衣": "Completion Pressing Supervisor",
	"包装": "Completion Packing Supervisor",
}

MANAGER_ROLE = "Completion Manager"
VIEWER_ROLE = "Completion Viewer"
ALL_COMPLETION_ROLES = (*DEPT_SUPERVISOR_ROLES.values(), MANAGER_ROLE, VIEWER_ROLE)
ADMIN_ROLES = ("System Manager", "Administrator")

STAGE_NA = "不适用"
STAGE_WAITING = "待前序"
STAGE_PENDING = "未完工"
STAGE_DRAFT = "草稿"
STAGE_RETURNED = "已退回"
STAGE_DONE = "已完工"
STAGE_SKIPPED = "已跳过"
# 勾选「本部门分多行提交」后：第 1 行已签名，同部门主管继续加行，点完成后才交下部门。
STAGE_MULTI = "多行中"

ACTIVE_EDITABLE_STAGE_STATUSES = (STAGE_PENDING, STAGE_DRAFT, STAGE_RETURNED)
COMPLETED_STAGE_STATUSES = (STAGE_DONE, STAGE_SKIPPED)

STATUS_IN_PROGRESS = "进行中"
STATUS_PENDING_APPROVAL = "待经理审批"
STATUS_RETURNED = "已退回"
STATUS_COMPLETED = "已完成"

_PROCESS_PREFIX_MAP = (
	("织", "织机"),
	("查片", "查片"),
	("缝", "缝挑"),
	("洗", "洗水"),
	("车", "车唛"),
	("烫", "烫衣"),
	("查补", "查补"),
	("包", "包装"),
)


def resolve_start_department(process: str | None) -> str:
	"""Map Production Order process name to the starting department."""
	text = (process or "").strip()
	if not text:
		return DEPARTMENTS[0]
	for prefix, dept in _PROCESS_PREFIX_MAP:
		if text.startswith(prefix):
			return dept
	if text in DEPARTMENTS:
		return text
	return DEPARTMENTS[0]


def build_initial_stages(start_department: str) -> list[dict]:
	"""Create the 8 ordered department stage rows for a new Completion Order."""
	if start_department not in DEPARTMENTS:
		raise ValueError(f"无效的起始部门: {start_department}")
	start_idx = DEPARTMENTS.index(start_department)
	rows: list[dict] = []
	for idx, dept in enumerate(DEPARTMENTS):
		if idx < start_idx:
			status = STAGE_NA
			work_group = ""
		elif idx == start_idx:
			status = STAGE_DRAFT
			work_group = DEFAULT_WORK_GROUP
		else:
			status = STAGE_WAITING
			work_group = DEFAULT_WORK_GROUP
		rows.append(
			{
				"department": dept,
				"department_order": idx + 1,
				"stage_status": status,
				"is_skipped": 0,
				"skip_reason": "",
				"work_group": work_group,
				"completion_date": None,
				"completed_qty": None,
				"issued_qty": None,
				"order_variance": None,
				"variance_status": "",
				"prev_department": "",
				"prev_completed_qty": None,
				"has_prev_dept": 0,
				"prev_variance": None,
				"variance_reason": "",
				"supervisor_signature": "",
				"signed_by": "",
				"signed_by_name": "",
				"signed_on": None,
			}
		)
	return rows


def get_user_departments(roles) -> list[str]:
	"""Return ordered departments that the user's roles may operate on."""
	role_set = set(roles or ())
	if role_set & set(ADMIN_ROLES):
		return list(DEPARTMENTS)
	return [dept for dept in DEPARTMENTS if DEPT_SUPERVISOR_ROLES[dept] in role_set]


def can_create_for_department(roles, start_department: str) -> bool:
	"""Only a supervisor of the starting department (or admin) may create the order."""
	return start_department in get_user_departments(roles)


def can_edit_department(roles, department: str) -> bool:
	"""Only the department supervisor (or admin) may edit/sign a department row."""
	return department in get_user_departments(roles)


def can_approve_or_return(roles) -> bool:
	"""Only Completion Manager or System Manager/Administrator may approve or return."""
	role_set = set(roles or ())
	return bool(role_set & ({MANAGER_ROLE} | set(ADMIN_ROLES)))


def find_previous_completed_stage(stages: list[dict], dept_index: int) -> dict | None:
	"""Find the nearest prior physically completed stage, skipping N/A and Skipped rows."""
	for idx in range(dept_index - 1, -1, -1):
		row = stages[idx]
		if row.get("stage_status") == STAGE_DONE:
			return row
	return None


def compute_stage_variances(completed_qty: int, order_qty: int, prev_stage: dict | None) -> dict:
	"""Calculate variances against both Production Order qty and previous completed dept."""
	qty_val = int(completed_qty)
	order_val = int(order_qty or 0)
	order_variance = qty_val - order_val
	if order_variance < 0:
		variance_status = "少产"
	elif order_variance > 0:
		variance_status = "超产"
	else:
		variance_status = "平产"

	if prev_stage is not None and prev_stage.get("completed_qty") is not None:
		prev_qty = int(prev_stage["completed_qty"])
		return {
			"order_variance": order_variance,
			"variance_status": variance_status,
			"has_prev_dept": 1,
			"prev_department": prev_stage.get("department") or "",
			"prev_completed_qty": prev_qty,
			"prev_variance": qty_val - prev_qty,
		}

	return {
		"order_variance": order_variance,
		"variance_status": variance_status,
		"has_prev_dept": 0,
		"prev_department": "",
		"prev_completed_qty": None,
		"prev_variance": None,
	}


def _parse_non_negative_int(raw_value) -> int:
	if raw_value is None or raw_value == "" or isinstance(raw_value, bool):
		raise ValueError("请填写有效的完工数量")
	if isinstance(raw_value, float) and not raw_value.is_integer():
		raise ValueError("完工数量必须为整数")
	try:
		value = int(raw_value)
	except (TypeError, ValueError) as exc:
		raise ValueError("完工数量必须为整数") from exc
	if value < 0:
		raise ValueError("完工数量不能小于 0")
	return value


def _parse_optional_non_negative_int(raw_value, label: str) -> int | None:
	if raw_value is None or raw_value == "":
		return None
	if isinstance(raw_value, bool):
		raise ValueError(f"{label}必须为整数")
	if isinstance(raw_value, float) and not raw_value.is_integer():
		raise ValueError(f"{label}必须为整数")
	try:
		value = int(raw_value)
	except (TypeError, ValueError) as exc:
		raise ValueError(f"{label}必须为整数") from exc
	if value < 0:
		raise ValueError(f"{label}不能小于 0")
	return value


def normalize_packing_quantities(completed_qty, shipped_qty=None, stock_qty=None) -> dict:
	"""Validate the optional 出货数 / 库存数 entered by the packing department."""
	shipped = _parse_optional_non_negative_int(shipped_qty, "出货数")
	stock = _parse_optional_non_negative_int(stock_qty, "库存数")
	if shipped is None and stock is None:
		return {"shipped_qty": None, "stock_qty": None}
	if completed_qty is None or completed_qty == "":
		raise ValueError("请先填写包装完工数，再填写出货数和库存数")
	completed = _parse_non_negative_int(completed_qty)
	if shipped is not None and stock is not None and shipped + stock > completed:
		raise ValueError("出货数与库存数之和不能大于包装完工数")
	return {"shipped_qty": shipped, "stock_qty": stock}


def normalize_issued_qty(department: str | None, raw_value) -> int | None:
	"""发织数 (织机) / 发缝数 (缝挑) are optional manual numbers; other departments never keep one."""
	label = ISSUED_QTY_LABELS.get(department or "")
	if not label:
		return None
	return _parse_optional_non_negative_int(raw_value, label)


def department_total(own_qty, extra_qtys) -> int | None:
	"""Sum the first row and every extra signed row of one department (None when nothing entered)."""
	extras = [int(q) for q in (extra_qtys or ()) if q is not None and q != ""]
	if (own_qty is None or own_qty == "") and not extras:
		return None
	return int(own_qty or 0) + sum(extras)


def _reason_rule(variances: dict) -> tuple[bool, str]:
	if not variances.get("has_prev_dept"):
		return variances["order_variance"] < 0, "少产必须填写原因"
	return int(variances.get("prev_variance") or 0) < 0, "少于前道完工数量必须填写原因"


def validate_extra_entry(
	entry_input: dict,
	department: str,
	order_qty: int,
	current_total: int | None,
	prev_stage: dict | None,
	is_last: bool = False,
) -> dict:
	"""Validate one extra row added to a department that is in 多行中.

	Only the last row of a department compares 对比款号 / 对比上部门 (on the department total),
	so a shortage reason is only required when this row finishes the department.
	"""
	signature_url = (entry_input.get("signature_url") or "").strip()
	if not signature_url:
		raise ValueError("提交前必须完成主管签名")

	work_group = (entry_input.get("work_group") or "").strip()
	if work_group not in VALID_WORK_GROUPS:
		raise ValueError("请选择有效的组别")

	completion_date = entry_input.get("completion_date")
	if not completion_date or not str(completion_date).strip():
		raise ValueError("请填写完工日期")

	completed_qty = _parse_non_negative_int(entry_input.get("completed_qty"))
	if completed_qty <= 0:
		raise ValueError("新增行的完工数必须大于 0")
	issued_qty = normalize_issued_qty(department, entry_input.get("issued_qty"))

	new_total = int(current_total or 0) + completed_qty
	variances = compute_stage_variances(new_total, order_qty, prev_stage)
	variance_reason = (entry_input.get("variance_reason") or "").strip()
	if is_last:
		needs_reason, reason_error = _reason_rule(variances)
		if needs_reason and not variance_reason:
			raise ValueError(reason_error)

	return {
		"department": department,
		"work_group": work_group,
		"completion_date": str(completion_date).strip(),
		"completed_qty": completed_qty,
		"issued_qty": issued_qty,
		"variance_reason": variance_reason,
		"supervisor_signature": signature_url,
		"new_total": new_total,
		**variances,
	}


def validate_department_finish(
	department_total_qty: int | None, order_qty: int, prev_stage: dict | None, variance_reason: str = ""
) -> dict:
	"""Close a 多行中 department: compare its total and require a reason when short."""
	variances = compute_stage_variances(int(department_total_qty or 0), order_qty, prev_stage)
	reason = (variance_reason or "").strip()
	needs_reason, reason_error = _reason_rule(variances)
	if needs_reason and not reason:
		raise ValueError(reason_error)
	return {**variances, "variance_reason": reason}


def validate_stage_submission(
	stage_input: dict,
	order_qty: int,
	prev_stage: dict | None,
	department: str | None = None,
) -> dict:
	"""Validate and normalize stage fields before signing & completing a department."""
	signature_url = (stage_input.get("signature_url") or stage_input.get("supervisor_signature") or "").strip()
	if not signature_url:
		raise ValueError("提交完工单前必须完成主管签名")

	is_skipped = 1 if int(stage_input.get("is_skipped") or 0) else 0
	if is_skipped:
		skip_reason = (stage_input.get("skip_reason") or "").strip()
		if not skip_reason:
			raise ValueError("勾选跳过本部门时必须填写跳过原因")
		return {
			"stage_status": STAGE_SKIPPED,
			"multi_row": 0,
			"is_skipped": 1,
			"skip_reason": skip_reason,
			"work_group": "",
			"completion_date": None,
			"completed_qty": None,
			"issued_qty": None,
			"shipped_qty": None,
			"stock_qty": None,
			"order_variance": None,
			"variance_status": "",
			"has_prev_dept": 0,
			"prev_department": "",
			"prev_completed_qty": None,
			"prev_variance": None,
			"variance_reason": "",
			"supervisor_signature": signature_url,
		}

	work_group = (stage_input.get("work_group") or "").strip()
	if work_group not in VALID_WORK_GROUPS:
		raise ValueError("请选择有效的组别")

	completion_date = stage_input.get("completion_date")
	if not completion_date or not str(completion_date).strip():
		raise ValueError("请填写完工日期")

	completed_qty = _parse_non_negative_int(stage_input.get("completed_qty"))
	issued_qty = normalize_issued_qty(department, stage_input.get("issued_qty"))
	# A returned department may already hold extra signed rows: compare on the department total.
	extra_total = int(stage_input.get("extra_total") or 0)
	variances = compute_stage_variances(completed_qty + extra_total, order_qty, prev_stage)
	if department == PACKING_DEPARTMENT:
		packing_quantities = normalize_packing_quantities(
			completed_qty,
			stage_input.get("shipped_qty"),
			stage_input.get("stock_qty"),
		)
	else:
		packing_quantities = {"shipped_qty": None, "stock_qty": None}

	variance_reason = (stage_input.get("variance_reason") or "").strip()
	multi_row = 1 if int(stage_input.get("multi_row") or 0) else 0
	if multi_row:
		# 多行提交：第 1 行不做欠数对比，部门完成时（最后一行）才对比并要求原因。
		return {
			"stage_status": STAGE_MULTI,
			"multi_row": 1,
			"is_skipped": 0,
			"skip_reason": "",
			"work_group": work_group,
			"completion_date": str(completion_date).strip(),
			"completed_qty": completed_qty,
			"issued_qty": issued_qty,
			**packing_quantities,
			**variances,
			"variance_reason": variance_reason,
			"supervisor_signature": signature_url,
		}
	if prev_stage is None or not variances.get("has_prev_dept"):
		needs_reason = variances["order_variance"] < 0
		reason_error = "少产必须填写原因"
	else:
		needs_reason = int(variances.get("prev_variance") or 0) < 0
		reason_error = "少于前道完工数量必须填写原因"
	if needs_reason and not variance_reason:
		raise ValueError(reason_error)

	return {
		"stage_status": STAGE_DONE,
		"multi_row": 0,
		"is_skipped": 0,
		"skip_reason": "",
		"work_group": work_group,
		"completion_date": str(completion_date).strip(),
		"completed_qty": completed_qty,
		"issued_qty": issued_qty,
		**packing_quantities,
		**variances,
		"variance_reason": variance_reason,
		"supervisor_signature": signature_url,
	}


def promote_next_stage(stages: list[dict], completed_idx: int) -> None:
	"""Move the immediate next waiting department into 未完工 after completion/skip."""
	next_idx = completed_idx + 1
	if next_idx < len(stages):
		next_status = stages[next_idx].get("stage_status")
		if next_status in (STAGE_WAITING, "", None):
			stages[next_idx]["stage_status"] = STAGE_PENDING


def compute_order_summary(stages: list[dict], approved: bool = False) -> dict:
	"""Derive overall header status, progress badge label, and latest completion metrics."""
	ordered = sorted(stages, key=lambda row: int(row.get("department_order") or 0))
	applicable = [row for row in ordered if row.get("stage_status") != STAGE_NA]
	completed_count = sum(1 for row in applicable if row.get("stage_status") in COMPLETED_STAGE_STATUSES)

	last_done = None
	for row in reversed(applicable):
		if row.get("stage_status") == STAGE_DONE:
			last_done = row
			break

	active_row = None
	for row in applicable:
		if row.get("stage_status") not in COMPLETED_STAGE_STATUSES:
			active_row = row
			break

	last_dept = (last_done.get("department") or "") if last_done else ""
	last_qty = last_done.get("completed_qty") if last_done else None
	last_var = last_done.get("order_variance") if last_done else None
	last_date = last_done.get("completion_date") if last_done else None

	if active_row is None:
		if approved:
			return {
				"overall_status": STATUS_COMPLETED,
				"current_department": "",
				"current_stage_status": "",
				"progress_label": STATUS_COMPLETED,
				"current_work_group": (last_done.get("work_group") or "") if last_done else "",
				"completed_stages_count": completed_count,
				"applicable_stages_count": len(applicable),
				"last_completed_department": last_dept,
				"last_completed_qty": last_qty,
				"last_order_variance": last_var,
				"last_completion_date": last_date,
			}
		return {
			"overall_status": STATUS_PENDING_APPROVAL,
			"current_department": "",
			"current_stage_status": "",
			"progress_label": STATUS_PENDING_APPROVAL,
			"current_work_group": (last_done.get("work_group") or "") if last_done else "",
			"completed_stages_count": completed_count,
			"applicable_stages_count": len(applicable),
			"last_completed_department": last_dept,
			"last_completed_qty": last_qty,
			"last_order_variance": last_var,
			"last_completion_date": last_date,
		}

	cur_dept = active_row.get("department") or ""
	cur_status = active_row.get("stage_status") or STAGE_PENDING
	if cur_status == STAGE_WAITING:
		cur_status = STAGE_PENDING
	overall_status = STATUS_RETURNED if cur_status == STAGE_RETURNED else STATUS_IN_PROGRESS
	progress_label = f"{cur_dept}-{cur_status}" if cur_dept else cur_status

	return {
		"overall_status": overall_status,
		"current_department": cur_dept,
		"current_stage_status": cur_status,
		"progress_label": progress_label,
		"current_work_group": active_row.get("work_group") or "",
		"completed_stages_count": completed_count,
		"applicable_stages_count": len(applicable),
		"last_completed_department": last_dept,
		"last_completed_qty": last_qty,
		"last_order_variance": last_var,
		"last_completion_date": last_date,
	}


def apply_manager_return(stages: list[dict], target_department: str) -> list[dict]:
	"""Reopen one signed department while preserving all other stages."""
	if target_department not in DEPARTMENTS:
		raise ValueError(f"无效的退回部门: {target_department}")

	updated = deepcopy(stages)
	if any(row.get("stage_status") == STAGE_RETURNED for row in updated):
		raise ValueError("请先等已退回部门重新提交，再退回其他部门")
	multi = next((row.get("department") for row in updated if row.get("stage_status") == STAGE_MULTI), None)
	if multi:
		raise ValueError(f"【{multi}】正在多行提交，请等其完成后再退回")

	target_row = next((row for row in updated if row.get("department") == target_department), None)
	if target_row is None:
		raise ValueError(f"单据中不存在部门: {target_department}")
	if target_row.get("stage_status") not in COMPLETED_STAGE_STATUSES:
		raise ValueError("只能退回到已完工或已跳过的部门")

	target_row.update(stage_status=STAGE_RETURNED, supervisor_signature="", signed_by="", signed_by_name="", signed_on=None)
	return updated
