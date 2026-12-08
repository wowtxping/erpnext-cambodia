"""Controller and permission guards for Style Piece Rate Approval."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime

from knitwear_piece_rate.domain.pricing import (
	COST_ROLE,
	DomainPermissionError,
	DomainValidationError,
	LINKING_RATE_UOM,
	MANAGER_ROLE,
	REQUESTER_ROLE,
	STATE_APPROVED,
	STATE_DRAFT,
	STATE_REJECTED,
	STATE_SUBMITTED,
	allowed_processes_for_roles,
	approval_rate_scopes,
	approval_work_groups,
	can_view_rate_approval,
	compute_linking_total_price,
	default_linking_rows,
	default_tiaozhuang_rows,
	is_admin_or_manager,
	normalize_approval_work_groups,
	normalize_linking_premium,
	normalize_text,
	validate_rate_approval_fields,
	validate_workflow_transition,
)


def _sync_production_order_fields(doc: Document) -> None:
	"""Always mirror factory/customer/style_no from the linked Production Order."""
	if not doc.production_order:
		return
	po = frappe.db.get_value(
		"Production Order",
		doc.production_order,
		["factory", "customer", "style_no"],
		as_dict=True,
	)
	if not po:
		frappe.throw(_("生产单 {0} 不存在").format(doc.production_order))
	doc.factory = normalize_text(po.get("factory"))
	doc.customer = normalize_text(po.get("customer"))
	doc.style_no = normalize_text(po.get("style_no"))


_CLAIMED_RATE_STATES = (STATE_SUBMITTED, STATE_APPROVED, STATE_REJECTED)


def _conflicting_work_groups(*, name, style_no, stage_process, work_mode, lock=False) -> list[str]:
	groups = approval_work_groups(work_mode)
	if not (style_no and stage_process and groups):
		return []

	filters = {
		"name": ["!=", name or ""],
		"docstatus": ["!=", 2],
		"style_no": style_no,
		"stage_process": stage_process,
	}
	fields = ["workflow_state", "work_mode"]
	if lock:
		# Lock competing drafts too so overlapping submissions cannot both pass.
		rows = frappe.qb.get_query(
			"Style Piece Rate Approval", filters=filters, fields=fields,
			for_update=True, ignore_permissions=True,
		).run(as_dict=True)
	else:
		filters["workflow_state"] = ["in", _CLAIMED_RATE_STATES]
		rows = frappe.get_list(
			"Style Piece Rate Approval", filters=filters, fields=fields, limit_page_length=0,
		)

	claimed_groups = {
		group for row in rows if row["workflow_state"] in _CLAIMED_RATE_STATES
		for group in approval_work_groups(row["work_mode"])
	}
	return [group for group in groups if group in claimed_groups]


def _check_group_submission(doc: Document) -> None:
	conflicts = _conflicting_work_groups(
		name=doc.name, style_no=doc.style_no, stage_process=doc.stage_process,
		work_mode=doc.work_mode, lock=True,
	)
	if conflicts:
		frappe.throw(
			_("款号 {0} 的工序「{1}」已有以下组别提交过单价：{2}。请为其他组别新建审批，已退回的单据请在原单修改。").format(
				frappe.bold(doc.style_no), frappe.bold(doc.stage_process), "、".join(conflicts)
			)
		)


def _next_version_number(doc: Document) -> int:
	"""Advance the version across previous approvals covering any selected group."""
	target_scopes = approval_rate_scopes(doc)
	rows = frappe.get_all(
		"Style Piece Rate Approval",
		filters={
			"docstatus": 1,
			"style_no": doc.style_no,
			"stage_process": doc.stage_process,
			"name": ["!=", doc.name or ""],
		},
		fields=["factory", "customer", "style_no", "stage_process", "work_mode", "supplier", "version_no"],
	)
	max_ver = 0
	for r in rows:
		if target_scopes & approval_rate_scopes(r):
			max_ver = max(max_ver, int(r.get("version_no") or 0))
	return max_ver + 1


class StylePieceRateApproval(Document):
	def onload(self):
		if self.submitted_by:
			self.set_onload(
				"submitted_by_fullname",
				frappe.db.get_value("User", self.submitted_by, "full_name") or self.submitted_by,
			)
		if self.approved_by:
			self.set_onload(
				"approved_by_fullname",
				frappe.db.get_value("User", self.approved_by, "full_name") or self.approved_by,
			)

	def _sync_linking_breakdown(self, *, include_empty_special: bool) -> None:
		self.rate_uom = LINKING_RATE_UOM
		self.currency = "USD"
		main_rows = default_linking_rows(
			self.get("linking_items"), include_empty_special=include_empty_special
		)
		tz_rows = default_tiaozhuang_rows(self.get("tiaozhuang_items"))
		self.set("linking_items", main_rows)
		self.set("tiaozhuang_items", tz_rows)
		premium = normalize_linking_premium(self.get("linking_premium"))
		self.linking_premium = premium
		self.unit_price = compute_linking_total_price(
			self.get("linking_items"), self.get("tiaozhuang_items"), premium
		)

	def validate(self):
		prev_doc = self.get_doc_before_save()
		prev_state = normalize_text(prev_doc.get("workflow_state")) if prev_doc else None
		next_state = normalize_text(self.workflow_state) or STATE_DRAFT
		self.workflow_state = next_state

		if prev_state != STATE_SUBMITTED:
			_sync_production_order_fields(self)
			self.supplier = None

		if prev_state != STATE_SUBMITTED:
			if self.stage_process == "缝盘":
				include_empty_special = next_state != STATE_SUBMITTED
				try:
					self._sync_linking_breakdown(include_empty_special=include_empty_special)
				except DomainValidationError as exc:
					frappe.throw(str(exc))
			else:
				if self.stage_process == "织机":
					# Keep the original pricing basis for existing knitting quotations.
					previous_unit = prev_doc.rate_uom if prev_doc and prev_doc.stage_process == "织机" else None
					self.rate_uom = normalize_text(previous_unit) or LINKING_RATE_UOM
				elif not normalize_text(self.rate_uom):
					self.rate_uom = "件"
				self.linking_premium = 0
				self.set("linking_items", [])
				self.set("tiaozhuang_items", [])

		try:
			# Check groups against the process only when they are (re)chosen, so
			# legacy approvals already in review are not blocked.
			groups_changed = prev_doc is None or any(
				self.get(field) != prev_doc.get(field) for field in ("stage_process", "work_mode")
			)
			self.work_mode = normalize_approval_work_groups(
				self.work_mode, self.stage_process if groups_changed else None
			)
			validate_rate_approval_fields(self.as_dict())
		except DomainValidationError as exc:
			frappe.throw(str(exc))

		if next_state in (STATE_DRAFT, STATE_REJECTED) and prev_state != STATE_SUBMITTED:
			self.manager_signature = None

		user = frappe.session.user
		roles = frappe.get_roles(user)
		try:
			validate_workflow_transition(
				user=user,
				roles=roles,
				prev_state=prev_state,
				next_state=next_state,
				prev_doc=prev_doc.as_dict() if prev_doc else None,
				curr_doc=self.as_dict(),
			)
		except DomainPermissionError as exc:
			frappe.throw(str(exc), frappe.PermissionError)
		except DomainValidationError as exc:
			frappe.throw(str(exc))

		is_sending = next_state == STATE_SUBMITTED and prev_state != STATE_SUBMITTED
		is_reassigning_returned_groups = prev_state == STATE_REJECTED and any(
			self.get(field) != prev_doc.get(field) for field in ("style_no", "stage_process", "work_mode")
		)
		if is_sending or is_reassigning_returned_groups:
			try:
				_check_group_submission(self)
			except frappe.QueryDeadlockError:
				frappe.throw(_("同款单价正在处理，请刷新后重试"))

		if prev_doc is None:
			self.version_no = None
			self.submitted_by = None
			self.submitted_on = None
			self.approved_by = None
			self.approved_on = None
			self.rejected_by = None
			self.rejected_on = None
			self.manager_signature = None

		if is_sending:
			self.submitted_by = user
			self.submitted_on = now_datetime()
		elif next_state == STATE_REJECTED and prev_state == STATE_SUBMITTED:
			self.rejected_by = user
			self.rejected_on = now_datetime()
			self.supervisor_signature = None
			self.manager_signature = None
			if self.stage_process == "缝盘":
				self._sync_linking_breakdown(include_empty_special=True)

	def before_submit(self):
		if normalize_text(self.workflow_state) != STATE_APPROVED:
			frappe.throw(_("只能通过工作流「批准」提交单价审批单"), frappe.PermissionError)

		if not normalize_text(self.supervisor_signature):
			frappe.throw(_("缺少主管签字，不能批准"))
		if not normalize_text(self.manager_signature):
			frappe.throw(_("经理批准前必须先签字"))

		user = frappe.session.user
		self.approved_by = user
		self.approved_on = now_datetime()
		self.version_no = _next_version_number(self)

	def on_cancel(self):
		linked = frappe.db.exists(
			"Production Piece Cost",
			{"rate_approval": self.name, "docstatus": ["!=", 2]},
		)
		if linked:
			frappe.throw(
				_("已有生产计件成本批次 {0} 锁定了此单价版本，禁止作废历史版本").format(linked)
			)


def get_permission_query_conditions(user: str | None = None) -> str:
	user = user or frappe.session.user
	roles = set(frappe.get_roles(user))
	if is_admin_or_manager(user, roles):
		return ""

	clauses = []
	allowed = sorted(allowed_processes_for_roles(roles))
	escaped_user = frappe.db.escape(user)
	peer_clause = (
		"(`tabStyle Piece Rate Approval`.`docstatus` != 2 "
		f"AND `tabStyle Piece Rate Approval`.`workflow_state` IN ({frappe.db.escape(STATE_SUBMITTED)}, {frappe.db.escape(STATE_APPROVED)}) "
		"AND IFNULL(`tabStyle Piece Rate Approval`.`style_no`, '') != '' "
		"AND EXISTS ("
		"SELECT 1 FROM `tabStyle Piece Rate Approval` AS `own_pra` "
		"WHERE `own_pra`.`docstatus` != 2 "
		f"AND `own_pra`.`workflow_state` IN ({frappe.db.escape(STATE_SUBMITTED)}, {frappe.db.escape(STATE_APPROVED)}) "
		"AND `own_pra`.`style_no` = `tabStyle Piece Rate Approval`.`style_no` "
		"AND `own_pra`.`stage_process` = `tabStyle Piece Rate Approval`.`stage_process` "
		f"AND (`own_pra`.`owner` = {escaped_user} OR `own_pra`.`submitted_by` = {escaped_user})"
		"))"
	)
	if REQUESTER_ROLE in roles:
		clauses.append(
			f"(`tabStyle Piece Rate Approval`.`owner` = {escaped_user} "
			f"OR `tabStyle Piece Rate Approval`.`submitted_by` = {escaped_user} "
			f"OR {peer_clause})"
		)
	elif allowed:
		escaped_procs = ", ".join(frappe.db.escape(p) for p in allowed)
		clauses.append(
			f"(`tabStyle Piece Rate Approval`.`stage_process` in ({escaped_procs}) "
			f"AND (`tabStyle Piece Rate Approval`.`owner` = {escaped_user} "
			f"OR `tabStyle Piece Rate Approval`.`submitted_by` = {escaped_user} "
			f"OR {peer_clause}))"
		)

	if COST_ROLE in roles:
		clauses.append(
			"(`tabStyle Piece Rate Approval`.`docstatus` = 1 "
			f"AND `tabStyle Piece Rate Approval`.`workflow_state` = {frappe.db.escape(STATE_APPROVED)})"
		)

	if not clauses:
		return "1=0"
	return "(" + " OR ".join(clauses) + ")"


def has_permission(doc: Document | str | None = None, ptype: str = "read", user: str | None = None, debug: bool = False) -> bool:
	"""Enforce submitter-only visibility for supervisors while admins/managers see all approvals."""
	user = user or frappe.session.user
	roles = set(frappe.get_roles(user))
	if user == "Administrator" or "System Manager" in roles:
		return True

	if doc is None or isinstance(doc, str):
		return True

	before = doc.get_doc_before_save() if hasattr(doc, "get_doc_before_save") else None
	if before is not None:
		persisted_proc = normalize_text(before.get("stage_process")) or normalize_text(doc.get("stage_process"))
		persisted_state = normalize_text(before.get("workflow_state")) or STATE_DRAFT
		persisted_owner = normalize_text(before.get("owner")) or normalize_text(doc.get("owner"))
		persisted_submitted_by = normalize_text(before.get("submitted_by")) or normalize_text(doc.get("submitted_by"))
		persisted_docstatus = int(before.get("docstatus") or 0)
		persisted_style_no = normalize_text(before.get("style_no")) or normalize_text(doc.get("style_no"))
	elif not doc.is_new() and doc.name:
		if (
			ptype in ("read", "print", "email", "export", "report", "select")
			and normalize_text(doc.get("owner"))
			and normalize_text(doc.get("stage_process"))
			and normalize_text(doc.get("workflow_state"))
		):
			persisted_proc = normalize_text(doc.get("stage_process"))
			persisted_state = normalize_text(doc.get("workflow_state")) or STATE_DRAFT
			persisted_owner = normalize_text(doc.get("owner"))
			persisted_submitted_by = normalize_text(doc.get("submitted_by"))
			persisted_docstatus = int(doc.get("docstatus") or 0)
			persisted_style_no = normalize_text(doc.get("style_no"))
		else:
			row = frappe.db.get_value(
				"Style Piece Rate Approval",
				doc.name,
				["stage_process", "workflow_state", "owner", "submitted_by", "docstatus", "style_no"],
				as_dict=True,
			) or {}
			persisted_proc = normalize_text(row.get("stage_process")) or normalize_text(doc.get("stage_process"))
			persisted_state = normalize_text(row.get("workflow_state")) or STATE_DRAFT
			persisted_owner = normalize_text(row.get("owner")) or normalize_text(doc.get("owner"))
			persisted_submitted_by = normalize_text(row.get("submitted_by")) or normalize_text(doc.get("submitted_by"))
			persisted_docstatus = int(row.get("docstatus") or 0)
			persisted_style_no = normalize_text(row.get("style_no")) or normalize_text(doc.get("style_no"))
	else:
		persisted_proc = normalize_text(doc.get("stage_process"))
		persisted_state = STATE_DRAFT
		persisted_owner = normalize_text(doc.get("owner")) or user
		persisted_submitted_by = normalize_text(doc.get("submitted_by"))
		persisted_docstatus = int(doc.get("docstatus") or 0)
		persisted_style_no = normalize_text(doc.get("style_no"))

	proc = normalize_text(doc.get("stage_process"))
	allowed = allowed_processes_for_roles(roles)
	is_manager = MANAGER_ROLE in roles

	if ptype in ("read", "print", "email", "export", "report", "select"):
		if doc.is_new():
			return is_manager or bool(allowed) or (COST_ROLE in roles) or (REQUESTER_ROLE in roles)
		shared_style_processes: set[tuple[str, str]] = set()
		is_own = user in {persisted_owner, persisted_submitted_by}
		if (
			not is_own
			and persisted_state in (STATE_SUBMITTED, STATE_APPROVED)
			and persisted_docstatus != 2
			and persisted_style_no
			and persisted_proc
			and not is_admin_or_manager(user, roles)
			and (REQUESTER_ROLE in roles or persisted_proc in allowed)
		):
			has_own_submitted = frappe.db.sql(
				"""
				SELECT name FROM `tabStyle Piece Rate Approval`
				WHERE docstatus != 2
				  AND workflow_state IN (%s, %s)
				  AND style_no = %s
				  AND stage_process = %s
				  AND (owner = %s OR submitted_by = %s)
				LIMIT 1
				""",
				(STATE_SUBMITTED, STATE_APPROVED, persisted_style_no, persisted_proc, user, user),
			)
			if has_own_submitted:
				shared_style_processes.add((persisted_style_no, persisted_proc))
		return can_view_rate_approval(
			user,
			roles,
			{
				"stage_process": persisted_proc,
				"workflow_state": persisted_state,
				"owner": persisted_owner,
				"submitted_by": persisted_submitted_by,
				"docstatus": persisted_docstatus,
				"style_no": persisted_style_no,
			},
			shared_style_processes=shared_style_processes,
		)

	if ptype == "create":
		if REQUESTER_ROLE in roles:
			return True
		if not allowed:
			return False
		if proc and proc not in allowed:
			return False
		return True

	if ptype == "write":
		if persisted_state == STATE_SUBMITTED:
			return is_manager
		if persisted_state in (STATE_DRAFT, STATE_REJECTED):
			is_own = user in {persisted_owner, persisted_submitted_by}
			if REQUESTER_ROLE in roles:
				return bool(is_own)
			return bool(is_own and persisted_proc in allowed and (not proc or proc in allowed))
		return False

	if ptype == "submit":
		return is_manager

	if ptype == "delete":
		if persisted_docstatus != 0:
			return False
		if is_manager:
			return True
		if persisted_state in (STATE_DRAFT, STATE_REJECTED):
			is_own = user in {persisted_owner, persisted_submitted_by}
			if REQUESTER_ROLE in roles:
				return bool(is_own)
			return bool(is_own and persisted_proc in allowed)
		return False

	return True


@frappe.whitelist()
def check_duplicate_rate(
	production_order: str = "",
	stage_process: str = "",
	work_mode: str = "",
	effective_date: str = "",
	name: str = "",
):
	"""Warn about existing submissions for any selected group the user can see."""
	if not (production_order and stage_process and work_mode):
		return {"duplicate": False}
	po = frappe.db.get_value("Production Order", production_order, "style_no")
	conflicts = _conflicting_work_groups(
		name=name, style_no=normalize_text(po), stage_process=normalize_text(stage_process),
		work_mode=work_mode,
	)
	return {"duplicate": bool(conflicts), "groups": conflicts}


@frappe.whitelist()
def get_allowed_processes():
	"""Expose current user's supervisor processes for client UI filtering."""
	user = frappe.session.user
	roles = frappe.get_roles(user)
	if user == "Administrator" or "System Manager" in roles or REQUESTER_ROLE in roles:
		return ["织机", "缝盘", "后整"]
	return [p for p in ("织机", "缝盘", "后整") if p in allowed_processes_for_roles(roles)]


@frappe.whitelist()
def get_list_filter_options():
	"""Return permission-scoped counts for process, supervisor (owner), submitter, and customer filters."""
	rows = frappe.get_list(
		"Style Piece Rate Approval",
		fields=["stage_process", "owner", "submitted_by", "submitted_on", "customer", "style_no"],
		limit_page_length=0,
	)
	proc_counts: dict[str, int] = {}
	sup_counts: dict[str, int] = {}
	submitter_counts: dict[str, int] = {}
	submitter_today_counts: dict[str, int] = {}
	submitter_today_total = 0
	cust_counts: dict[str, int] = {}
	style_counts: dict[str, int] = {}
	emails: set[str] = set()
	today_str = frappe.utils.today()
	for r in rows:
		proc = (r.get("stage_process") or "").strip()
		if proc:
			proc_counts[proc] = proc_counts.get(proc, 0) + 1
		sup = (r.get("owner") or "").strip()
		if sup:
			sup_counts[sup] = sup_counts.get(sup, 0) + 1
			emails.add(sup)
		sub = (r.get("submitted_by") or "").strip()
		if sub:
			submitter_counts[sub] = submitter_counts.get(sub, 0) + 1
			emails.add(sub)
			sub_on = r.get("submitted_on")
			if sub_on and str(sub_on)[:10] == today_str:
				submitter_today_counts[sub] = submitter_today_counts.get(sub, 0) + 1
				submitter_today_total += 1
		cust = (r.get("customer") or "").strip()
		if cust:
			cust_counts[cust] = cust_counts.get(cust, 0) + 1
		style = (r.get("style_no") or "").strip()
		if style:
			style_counts[style] = style_counts.get(style, 0) + 1

	full_names: dict[str, str] = {}
	if emails:
		for u in frappe.get_all(
			"User",
			filters={"name": ["in", sorted(emails)]},
			fields=["name", "full_name"],
		):
			full_names[u["name"]] = (u.get("full_name") or u["name"]).strip()

	return {
		"total": len(rows),
		"processes": [
			{"value": k, "n": v}
			for k, v in sorted(proc_counts.items(), key=lambda x: -x[1])
		],
		"supervisors": [
			{"value": k, "label": full_names.get(k) or k, "n": v}
			for k, v in sorted(sup_counts.items(), key=lambda x: -x[1])
		],
		"submitters": [
			{
				"value": k,
				"label": full_names.get(k) or k,
				"today": submitter_today_counts.get(k, 0),
				"n": v,
			}
			for k, v in sorted(
				submitter_counts.items(),
				key=lambda x: (-submitter_today_counts.get(x[0], 0), -x[1], x[0]),
			)
		],
		"submitter_today_total": submitter_today_total,
		"customers": [
			{"value": k, "n": v}
			for k, v in sorted(cust_counts.items(), key=lambda x: -x[1])
		],
		"styles": [
			{"value": k, "n": v}
			for k, v in sorted(style_counts.items(), key=lambda x: (-x[1], x[0]))
		],
		"user_names": full_names,
	}
