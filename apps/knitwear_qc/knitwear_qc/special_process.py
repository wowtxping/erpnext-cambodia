"""特殊工序报告：QA「特殊工序抽查报告」+ 生产部「特殊工序全检报告」。

添加报告 → 搜索款号（生产单）→ 带出这个款备注的特殊工序，逐项查验：
- 计件单价审批（缝盘）里勾了「特殊工序」且有单价或说明的细项（如 D2-上领 + 说明）；
- 产前会议的「特殊要求」，一行（或一个分号）算一项。
检验员可以再手动加工序。每个疵点可标记属于哪个特殊工序，保存时按工序统计疵点数。

两种报告字段一样，区别只在拍照：
- QA 抽查：每条疵品/疵点都拍一张照片（和质检单一样，行上的 photo 字段）；
- 生产全检：先添加疵品/疵点，再在下面最多拍 2 张照片（defect_photo_1/2，和巡检报告一样）。
"""

from __future__ import annotations

import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint

SPOT_CHECK = "QC Special Process Spot Check"
FULL_INSPECTION = "QC Special Process Full Inspection"
# 前端 qc_special_process.js 的 DOCTYPES 必须一致（有测试校验）
DOCTYPES = (SPOT_CHECK, FULL_INSPECTION)
# 每条疵点都要拍照的报告
ROW_PHOTO_DOCTYPES = (SPOT_CHECK,)

SOURCE_PIECE_RATE = "计件单价"
SOURCE_MEETING = "产前会议"
SOURCE_MANUAL = "手动添加"

RESULT_PASS = "合格 Pass"
RESULT_FAIL = "不合格 Fail"
RESULT_NA = "不适用 N/A"
VERDICT_ACCEPT = "接受 Accept"
VERDICT_REJECT = "不接受 Reject"

CAMERA_SCRIPT = "QC Defect Log: camera"
PIECE_RATE_DOCTYPE = "Style Piece Rate Approval"
PIECE_RATE_ITEM = "Style Piece Rate Linking Item"
PIECE_RATE_REJECTED = "已退回"
MEETING_DOCTYPE = "Quality Meeting"
PROCESS_MAX = 140

NO_PROCESS_MSG = "请先添加至少一个特殊工序 / Add at least one special process"
NO_RESULT_MSG = "请判定每个特殊工序的结果：{0} / Set a result for every special process"


def _clean(text):
	return re.sub(r"\s+", " ", (text or "").strip())


def split_requirements(text):
	"""产前会议「特殊要求」→ 一项一行：按换行、中英文分号拆，去掉 1. / 1、/ (1) 这类编号。"""
	items = []
	for part in re.split(r"[\n\r;；]+", text or ""):
		part = re.sub(r"^\s*(?:[(（]?\d{1,2}[)）.、．:：]|[-•·*])\s*", "", part)
		part = _clean(part)
		if part and part not in items:
			items.append(part)
	return items


def merge_processes(existing, incoming):
	"""把带出的工序加到已有列表后面，同名不重复（已有行的结果、备注保持不变）。"""
	seen = {_clean(row.get("process_name")) for row in existing or () if _clean(row.get("process_name"))}
	added = []
	for row in incoming or ():
		name = _clean(row.get("process_name"))
		if name and name not in seen:
			seen.add(name)
			added.append(row)
	return added


def _piece_rate_processes(production_order, style_no):
	if not frappe.db.exists("DocType", PIECE_RATE_DOCTYPE):
		return []
	fields = ["name"]
	base = {"docstatus": ("<", 2), "stage_process": "缝盘"}
	meta = frappe.get_meta(PIECE_RATE_DOCTYPE)
	if meta.has_field("workflow_state"):
		base["workflow_state"] = ("!=", PIECE_RATE_REJECTED)
	order_by = "version_no desc, modified desc" if meta.has_field("version_no") else "modified desc"
	approval = None
	for key, value in (("production_order", production_order), ("style_no", style_no)):
		if not value:
			continue
		rows = frappe.get_all(PIECE_RATE_DOCTYPE, filters={**base, key: value}, fields=fields, order_by=order_by, limit=1)
		if rows:
			approval = rows[0].name
			break
	if not approval:
		return []
	out = []
	for row in frappe.get_all(
		PIECE_RATE_ITEM,
		filters={"parent": approval, "parenttype": PIECE_RATE_DOCTYPE, "is_special": 1},
		fields=["sub_process", "unit_price", "remarks", "parentfield", "idx"],
		order_by="parentfield asc, idx asc",
	):
		if not (row.unit_price or 0) > 0 and not _clean(row.remarks):
			continue  # 这个款没有这道特殊工序
		out.append({
			"process_name": _clean(row.sub_process)[:PROCESS_MAX],
			"requirement": _clean(row.remarks),
			"source": SOURCE_PIECE_RATE,
		})
	return out


def _meeting_processes(production_order):
	if not production_order or not frappe.db.exists("DocType", MEETING_DOCTYPE):
		return []
	rows = frappe.get_all(
		MEETING_DOCTYPE,
		filters={"production_order": production_order, "docstatus": ("<", 2)},
		fields=["special_requirements"],
		order_by="docstatus desc, meeting_datetime desc, modified desc",
		limit=1,
	)
	if not rows:
		return []
	return [
		{"process_name": item[:PROCESS_MAX], "requirement": item if len(item) > PROCESS_MAX else "", "source": SOURCE_MEETING}
		for item in split_requirements(rows[0].special_requirements)
	]


def style_special_processes(production_order, style_no=None):
	"""这个款（生产单）备注的特殊工序。只读工序名和说明，不需要计件/会议的权限。"""
	items = []
	for row in _piece_rate_processes(production_order, style_no) + _meeting_processes(production_order):
		items += merge_processes(items, [row])
	return items


def _guard(doctype, ptype="read"):
	if doctype not in DOCTYPES:
		frappe.throw(_("不支持的报告类型 / Unsupported report type"))
	if not frappe.has_permission(doctype, ptype):
		frappe.throw(_("没有权限 / Not permitted"), frappe.PermissionError)


def _order_header(production_order):
	po = frappe.get_doc("Production Order", production_order)
	po.check_permission("read")
	colours = []
	for row in po.get("size_detail") or []:
		c = _clean(row.get("color_name") or row.get("color_code"))
		if c and c not in colours:
			colours.append(c)
	return po, {
		"production_order": po.name,
		"customer": po.get("customer") or "",
		"customer_style": po.get("style_no") or "",
		"colour": "，".join(colours)[:140],
	}


@frappe.whitelist()
def draft_details(doctype: str, production_order: str):
	"""添加报告时：生产单表头 + 这个款的特殊工序。"""
	_guard(doctype, "create")
	po, header = _order_header(production_order)
	return {**header, "processes": style_special_processes(po.name, po.get("style_no"))}


@frappe.whitelist()
def get_style_processes(doctype: str, production_order: str):
	"""草稿里「重新加载特殊工序」。"""
	_guard(doctype, "read")
	po, _header = _order_header(production_order)
	return style_special_processes(po.name, po.get("style_no"))


@frappe.whitelist()
def get_camera_script(doctype: str):
	"""质检单的拍照框（Client Script「QC Defect Log: camera」），QA 抽查报告每条疵点拍照时复用。

	Client Script 只有管理员能读，所以由这里按报告权限返回脚本内容。"""
	_guard(doctype, "read")
	row = frappe.db.get_value("Client Script", CAMERA_SCRIPT, ["script", "enabled"], as_dict=True)
	if not row or not cint(row.enabled):
		return ""
	return row.script or ""


def summarize(processes, defects):
	"""按工序统计疵点数；返回 (疵品数, 疵点数)。有疵点而没判定的工序记为不合格。"""
	counts = {}
	defective = 0
	points = 0
	for row in defects or ():
		n = max(cint(row.get("defect_qty")) or 1, 0)
		points += n
		if not cint(row.get("is_child")):
			defective += 1
		key = _clean(row.get("special_process"))
		if key:
			counts[key] = counts.get(key, 0) + n
	for row in processes or ():
		n = counts.get(_clean(row.get("process_name")), 0)
		row.defect_count = n
		if n and not row.get("result"):
			row.result = RESULT_FAIL
	return defective, points


class SpecialProcessReport(Document):
	def validate(self):
		if self.production_order and (not self.customer_style or not self.customer):
			_po, header = _order_header(self.production_order)
			self.customer = self.customer or header["customer"]
			self.customer_style = self.customer_style or header["customer_style"]
		for row in self.process_items:
			row.process_name = _clean(row.process_name)[:PROCESS_MAX]
			if not row.source:
				row.source = SOURCE_MANUAL
		self.defective_qty, self.defect_qty = summarize(self.process_items, self.defect_log)
		if self.doctype in ROW_PHOTO_DOCTYPES:
			for field in ("defect_photo_1", "defect_photo_2"):
				if self.meta.has_field(field):
					self.set(field, None)

	def before_submit(self):
		from knitwear_qc.qc_report_signature import require_qc_signature

		if not self.process_items:
			frappe.throw(_(NO_PROCESS_MSG))
		pending = [row.process_name for row in self.process_items if not row.result]
		if pending:
			frappe.throw(_(NO_RESULT_MSG).format("、".join(pending)))
		if not self.verdict:
			failed = any(row.result == RESULT_FAIL for row in self.process_items)
			self.verdict = VERDICT_REJECT if failed else VERDICT_ACCEPT
		require_qc_signature(self)
