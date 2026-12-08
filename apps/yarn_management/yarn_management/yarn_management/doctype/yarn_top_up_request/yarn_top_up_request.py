"""补纱申请 (Yarn Top-up Request): 业务跟单 → 生产经理 → 收货人 three signatures.

生产经理签字 = 补纱发出: the picked 分缸 Yarn Records are deducted (issued_weight_kg +=)
and the request goes 在途; 收货人签收 → 已签收 (no further stock change).
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document

from yarn_management.domain.constants import (
	QC_APPROVED_STATUSES,
	TOPUP_CANCELLED,
	TOPUP_DRAFT,
	TOPUP_SOURCE_ISSUE_STATUSES,
)
from yarn_management.domain.topup import (
	TOPUP_STEP_ROLE_LABEL,
	TOPUP_STEPS,
	can_cancel_status,
	can_topup_cancel,
	can_topup_step,
	check_topup_lots,
	is_topup_locked,
	next_topup_status,
	normalize_topup_lines,
	topup_spec_problem,
	total_topup_weight,
)
from yarn_management.domain.workflow import yarn_record_belongs_to
from yarn_management.yarn_management.utils import get_shared_yarn_records

LOT_FIELDS = ["name", "composition_summary", "color_name", "dye_lot", "yarn_count", "shelf_location", "current_stock_weight_kg"]
STOCK_FILTERS = {
	"is_stocked": 1,
	"is_closed": 0,
	"qc_status": ["in", list(QC_APPROVED_STATUSES)],
	"current_stock_weight_kg": [">", 0],
}

ISSUE_HEADER_FIELDS = ("production_order", "style_no", "customer", "work_group", "issue_date", "issue_status")
LINE_FIELDS = ("source_issue_item", "yarn_record", "composition_summary", "color_name", "yarn_count", "dye_lot", "issued_weight_kg")

SIGN_FIELDS = {
	"request": ("requester_signature", "requester_signed_by", "requester_name", "requester_signed_on"),
	"approve": ("manager_signature", "manager_signed_by", "manager_name", "manager_signed_on"),
	"receive": ("receiver_signature", "receiver_signed_by", "receiver_name", "receiver_signed_on"),
}


def _issue_header(yarn_issue: str) -> dict:
	head = frappe.db.get_value("Yarn Issue", yarn_issue, list(ISSUE_HEADER_FIELDS), as_dict=True)
	if not head:
		frappe.throw(_("纱线出库单 {0} 不存在").format(yarn_issue))
	if head.issue_status not in TOPUP_SOURCE_ISSUE_STATUSES:
		frappe.throw(
			_("纱线出库单 {0} 状态为【{1}】，只能对已提交（待签收 / 已签收）的出库单申请补纱").format(
				yarn_issue, head.issue_status or "-"
			)
		)
	return head


def _issue_lines(yarn_issue: str) -> list[dict]:
	rows = frappe.get_all(
		"Yarn Issue Item",
		filters={"parent": yarn_issue, "parenttype": "Yarn Issue", "parentfield": "items"},
		fields=["name", "yarn_record", "composition_summary", "color_name", "yarn_count", "dye_lot", "issue_weight_kg"],
		order_by="idx asc",
	)
	return [
		{
			"source_issue_item": r.name,
			"yarn_record": r.yarn_record,
			"composition_summary": r.composition_summary or "",
			"color_name": r.color_name or "",
			"yarn_count": r.yarn_count or "",
			"dye_lot": r.dye_lot or "",
			"issued_weight_kg": round(float(r.issue_weight_kg or 0), 2),
		}
		for r in rows
	]


def _stock_lots(production_order: str) -> list[dict]:
	"""In-stock, QC-passed 缸 of this PO (plus 多款共用 of the same customer) to pick 分缸号 from."""
	if not production_order:
		return []
	own = frappe.get_all(
		"Yarn Record",
		filters={**STOCK_FILTERS, "production_order": production_order},
		fields=LOT_FIELDS,
		order_by="creation asc",
		limit_page_length=500,
	)
	rows = own + get_shared_yarn_records(production_order, STOCK_FILTERS, LOT_FIELDS)
	return [
		{
			"name": r["name"],
			"composition_summary": r.get("composition_summary") or "",
			"color_name": r.get("color_name") or "",
			"dye_lot": r.get("dye_lot") or "",
			"yarn_count": r.get("yarn_count") or "",
			"shelf_location": r.get("shelf_location") or "",
			"current_stock_weight_kg": round(float(r.get("current_stock_weight_kg") or 0), 2),
		}
		for r in rows
	]


def _require_topup_access():
	if not (frappe.has_permission("Yarn Top-up Request", "create") or frappe.has_permission("Yarn Top-up Request", "write")):
		frappe.throw(_("没有补纱申请权限"), frappe.PermissionError)


class YarnTopupRequest(Document):
	def validate(self):
		prev = self.get_doc_before_save() if not self.is_new() else None
		in_flow = bool(self.flags.get("allow_topup_transition"))
		is_admin = "System Manager" in set(frappe.get_roles())
		if not in_flow:
			if prev and is_topup_locked(prev.topup_status) and not is_admin:
				frappe.throw(_("补纱申请已签字或已取消，不能直接修改"), frappe.PermissionError)
			prev_status = prev.topup_status if prev else TOPUP_DRAFT
			if (self.topup_status or TOPUP_DRAFT) != (prev_status or TOPUP_DRAFT):
				frappe.throw(_("请通过签字流程变更补纱状态"), frappe.PermissionError)
			guarded = [f for fields in SIGN_FIELDS.values() for f in fields] + ["cancelled_by", "cancel_reason"]
			for f in guarded:
				if (self.get(f) or None) != ((prev.get(f) if prev else None) or None):
					frappe.throw(_("签名只能通过签字按钮完成"), frappe.PermissionError)
		if not self.topup_status:
			self.topup_status = TOPUP_DRAFT

		if self.yarn_issue and not is_topup_locked(self.topup_status):
			head = _issue_header(self.yarn_issue)
			for key in ("production_order", "style_no", "customer", "work_group", "issue_date"):
				self.set(key, head.get(key))
			self._sync_lines_from_issue()

		self.total_topup_weight_kg = total_topup_weight([r.as_dict() for r in self.items or []])

	def _sync_lines_from_issue(self):
		source = {r["source_issue_item"]: r for r in _issue_lines(self.yarn_issue)}
		for row in self.items or []:
			src = source.get(row.source_issue_item or "")
			if not src:
				frappe.throw(_("第 {0} 行不属于纱线出库单 {1}，请重新加载").format(row.idx, self.yarn_issue))
			for f in LINE_FIELDS:
				row.set(f, src[f])
			row.topup_weight_kg = round(float(row.topup_weight_kg or 0), 2)
			self._sync_stock_lot(row)

	def _sync_stock_lot(self, row):
		if not row.topup_yarn_record:
			row.topup_dye_lot = ""
			row.topup_shelf_location = ""
			row.topup_stock_weight_kg = 0
			return
		rec = frappe.db.get_value(
			"Yarn Record",
			row.topup_yarn_record,
			["composition_summary", "color_name", "yarn_count", "dye_lot", "shelf_location", "current_stock_weight_kg", "production_order", "is_shared", "customer"],
			as_dict=True,
		)
		if not rec:
			frappe.throw(_("第 {0} 行分缸号的纱线记录 {1} 不存在").format(row.idx, row.topup_yarn_record))
		if not yarn_record_belongs_to(rec, self.production_order, self.customer):
			frappe.throw(_("第 {0} 行分缸号 {1} 不属于生产单 {2}").format(row.idx, rec.dye_lot, self.production_order))
		problem = topup_spec_problem(row.as_dict(), rec)
		if problem:
			frappe.throw(_("第 {0} 行分缸号 {1}：{2}").format(row.idx, rec.dye_lot, problem))
		row.topup_dye_lot = rec.dye_lot or ""
		row.topup_shelf_location = rec.shelf_location or ""
		row.topup_stock_weight_kg = round(float(rec.current_stock_weight_kg or 0), 2)


@frappe.whitelist()
def get_issue_lines(yarn_issue: str) -> dict:
	"""Yarn lines of an existing 纱线出库单 for 业务跟单 to fill 分缸号 + 补纱重量."""
	_require_topup_access()
	head = _issue_header(yarn_issue)
	lines = _issue_lines(yarn_issue)
	if not lines:
		frappe.throw(_("纱线出库单 {0} 没有纱线明细").format(yarn_issue))
	return {"header": head, "lines": lines, "lots": _stock_lots(head.production_order)}


@frappe.whitelist()
def get_topup_lots(production_order: str) -> list[dict]:
	"""分缸号 choices: in-stock 缸 of the PO, client filters by the line's composition + colour + 纱支."""
	_require_topup_access()
	return _stock_lots(production_order)


def _load_stock_records(doc, lock: bool) -> dict:
	names = sorted({r.topup_yarn_record for r in doc.items or [] if r.topup_yarn_record})
	recs = {}
	for n in names:
		if not frappe.db.exists("Yarn Record", n):
			continue  # reported per line by check_topup_lots
		recs[n] = frappe.get_doc("Yarn Record", n, for_update=True) if lock else frappe.get_doc("Yarn Record", n)
	return recs


def _check_stock(doc, lock: bool) -> tuple[dict, dict]:
	"""Check every line against the stock records (re-read under row locks when ``lock``) before any deduction.

	The lines carry the 原出库明细 spec snapshot (成分/颜色/纱支); a record whose spec, PO/customer,
	availability or stock changed since the request was saved is rejected here and nothing is deducted.
	"""
	lines = [r.as_dict() for r in doc.items or []]
	if any(not r.get("topup_yarn_record") for r in lines):
		frappe.throw(_("每一行都要选分缸号"))
	recs = _load_stock_records(doc, lock)
	try:
		need = check_topup_lots(
			lines,
			{n: rec.as_dict() for n, rec in recs.items()},
			doc.production_order,
			doc.customer,
			QC_APPROVED_STATUSES,
			yarn_record_belongs_to,
		)
	except ValueError as exc:
		frappe.throw(str(exc))
	return recs, need


def _deduct_stock(doc):
	"""补纱发出: add the 补纱重量 to each 分缸 record's issued weight (stock recomputes on save)."""
	recs, need = _check_stock(doc, lock=True)
	for name, w in need.items():
		rec = recs[name]
		rec.issued_weight_kg = round(float(rec.issued_weight_kg or 0.0) + w, 2)
		rec.flags.allow_system_sync = True
		rec.save(ignore_permissions=True)


@frappe.whitelist()
def sign_topup_request(name: str, step: str, signature_url: str, signer_name: str = "") -> dict:
	if step not in TOPUP_STEPS:
		frappe.throw(_("未知签字步骤"))
	doc = frappe.get_doc("Yarn Top-up Request", name)
	doc.check_permission("write")
	if not can_topup_step(step, frappe.get_roles()):
		frappe.throw(_("此步骤只能由【{0}】签字").format(TOPUP_STEP_ROLE_LABEL[step]), frappe.PermissionError)
	sig = (signature_url or "").strip()
	if not sig:
		frappe.throw(_("请先签名"))

	doc = frappe.get_doc("Yarn Top-up Request", name, for_update=True)
	try:
		new_status = next_topup_status(step, doc.topup_status)
	except ValueError as exc:
		frappe.throw(str(exc))

	if step == "request":
		if not doc.yarn_issue:
			frappe.throw(_("请选择纱线出库单"))
		try:
			cleaned = normalize_topup_lines([r.as_dict() for r in doc.items or []])
		except ValueError as exc:
			frappe.throw(str(exc))
		keep = {c["name"] for c in cleaned}
		doc.set("items", [r for r in doc.items if r.name in keep])
		for idx, row in enumerate(doc.items, start=1):
			row.idx = idx
		_check_stock(doc, lock=False)

	if step == "approve":
		_deduct_stock(doc)

	sig_f, by_f, name_f, on_f = SIGN_FIELDS[step]
	doc.set(sig_f, sig)
	doc.set(by_f, frappe.session.user)
	doc.set(name_f, (signer_name or "").strip() or frappe.utils.get_fullname(frappe.session.user))
	doc.set(on_f, frappe.utils.now_datetime())
	doc.topup_status = new_status
	doc.flags.allow_topup_transition = True
	doc.save()
	return doc.as_dict()


@frappe.whitelist()
def cancel_topup_request(name: str, reason: str = "") -> dict:
	doc = frappe.get_doc("Yarn Top-up Request", name, for_update=True)
	doc.check_permission("write")
	if not can_topup_cancel(frappe.get_roles()):
		frappe.throw(_("只有业务跟单、生产经理或纱线仓库主管可以取消补纱申请"), frappe.PermissionError)
	if not can_cancel_status(doc.topup_status):
		frappe.throw(_("补纱申请状态为【{0}】，补纱已发出或已结束，不能取消").format(doc.topup_status))
	reason = (reason or "").strip()
	if not reason:
		frappe.throw(_("请填写取消原因"))
	doc.topup_status = TOPUP_CANCELLED
	doc.cancelled_by = frappe.session.user
	doc.cancel_reason = reason
	doc.flags.allow_topup_transition = True
	doc.save()
	return doc.as_dict()
