"""Controller and API endpoints for Accessory Receipt."""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.model.document import Document
from accessories_management.accessories_management.utils import fetch_po_snapshot
from accessories_management.domain.constants import (
	CUSTOM_ACCESSORY_CATEGORY,
	CUSTOM_ACCESSORY_SORT_ORDER,
	CUSTOM_ACCESSORY_TYPE_CODE,
	QC_NOT_ARRIVED,
	QC_PENDING,
	RECEIPT_CONFIRMED,
	RECEIPT_DRAFT,
	TRIM_NOT_CREATED,
)
from accessories_management.domain.sizes import (
	allocate_by_order_qty,
	normalized_allocations,
	size_total,
	validate_category_breakdown,
)
from accessories_management.domain.workflow import can_supervise, compute_receipt_variance


def _json_list(value) -> list[dict]:
	if not value:
		return []
	if isinstance(value, str):
		try:
			value = json.loads(value)
		except ValueError:
			return []
	return [row for row in value if isinstance(row, dict)]


class AccessoryReceipt(Document):
	def validate(self):
		if self.production_order:
			snap = fetch_po_snapshot(self.production_order)
			for key in ("style_no", "customer", "factory", "order_qty", "route_process", "delivery_date"):
				self.set(key, snap.get(key))

		prev = self.get_doc_before_save() if not self.is_new() else None
		allow_transition = bool(self.flags.get("allow_workflow_transition"))
		if not allow_transition:
			if (self.receipt_status or RECEIPT_DRAFT) == RECEIPT_CONFIRMED and (
				not prev or prev.receipt_status != RECEIPT_CONFIRMED
			):
				frappe.throw(_("请通过【确认接收】流程生成辅料记录"), frappe.PermissionError)
			if prev and prev.receipt_status == RECEIPT_CONFIRMED:
				if "System Manager" not in set(frappe.get_roles()):
					frappe.throw(_("该辅料接收单已确认生成辅料记录，不能直接修改"), frappe.PermissionError)

		for row in self.items or []:
			if not row.uom and row.accessory_type:
				row.uom = frappe.db.get_value("Accessory Type", row.accessory_type, "default_uom") or "PCS"

			policy = frappe.db.get_value("Accessory Type", row.accessory_type, "size_split_policy") or "不分码"
			use_breakdown = bool(int(row.get("use_category_breakdown") or 0))
			if policy == "必须分码" and row.size_split != "分码" and not use_breakdown and not row.shared_receipt:
				frappe.throw(_("第 {0} 行【{1}】必须按尺码分码或填写分类明细").format(row.idx, row.accessory_type))
			if row.shared_receipt and row.size_split == "分码":
				frappe.throw(_("第 {0} 行不能同时使用分码和多款共用").format(row.idx))
			if use_breakdown and row.shared_receipt:
				frappe.throw(_("第 {0} 行不能同时使用分类明细和多款共用").format(row.idx))

			if row.shared_receipt:
				row.use_category_breakdown = 0
				row.category_breakdown_json = ""
				total = int(row.shared_total_qty or 0)
				styles = _json_list(row.shared_styles_json)
				seen: set[str] = set()
				deduped = []
				for style_row in styles:
					po = (style_row.get("production_order") or "").strip()
					if not po or po in seen:
						continue
					seen.add(po)
					deduped.append(style_row)
				styles = deduped
				if not styles:
					frappe.throw(_("第 {0} 行勾选了多款共用，请至少选择一个款号").format(row.idx))
				if total <= 0:
					frappe.throw(_("第 {0} 行请填写共用总数量").format(row.idx))
				for style_row in styles:
					if not style_row.get("style_no") or not style_row.get("order_qty"):
						snap = fetch_po_snapshot(style_row.get("production_order"))
						style_row["style_no"] = snap.get("style_no") or style_row.get("style_no") or ""
						style_row["order_qty"] = int(snap.get("order_qty") or 0)
				# Split by each style's order qty (订单数比例), not evenly.
				allocations = allocate_by_order_qty(total, styles)
				for style_row, qty in zip(styles, allocations, strict=True):
					style_row["qty"] = qty
				row.shared_styles_json = json.dumps(styles, ensure_ascii=False)
				# 单据数量 is entered separately in the 多款共用 dialog; fall back to the received total.
				row.doc_qty = int(row.doc_qty or 0) or total
				row.received_qty = total
				row.size_total_qty = total
			elif use_breakdown:
				row.size_split = "不分码"
				row.size_run = ""
				row.size_qtys_json = ""
				try:
					cleaned_cat, total = validate_category_breakdown(
						_json_list(row.get("category_breakdown_json")),
						require_non_empty=False,
					)
				except ValueError as exc:
					frappe.throw(_("第 {0} 行【{1}】：{2}").format(row.idx, row.accessory_type, str(exc)))
				row.category_breakdown_json = json.dumps(cleaned_cat, ensure_ascii=False)
				row.received_qty = total
				row.size_total_qty = total
			elif row.size_split == "分码":
				row.category_breakdown_json = ""
				size_rows = _json_list(row.size_qtys_json)
				total = size_total(size_rows)
				row.size_total_qty = total
				row.received_qty = total
				if not int(row.doc_qty or 0):
					row.doc_qty = total
			else:
				row.category_breakdown_json = ""
				row.size_total_qty = int(row.received_qty or 0)

			try:
				var = compute_receipt_variance(row.doc_qty, row.received_qty)
			except ValueError as exc:
				frappe.throw(str(exc))
			row.doc_qty = int(row.doc_qty or 0)
			row.received_qty = int(row.received_qty or 0)
			row.variance_qty = var["variance_qty"]
			row.variance_status = var["variance_status"]

		if not self.receipt_status:
			self.receipt_status = RECEIPT_DRAFT


@frappe.whitelist()
def get_production_order_info(production_order: str, receipt_name: str | None = None) -> dict:
	frappe.has_permission("Production Order", "read", production_order, throw=True)
	frappe.has_permission("Accessory Record", "read", throw=True)
	snap = fetch_po_snapshot(production_order)
	types = frappe.get_all(
		"Accessory Type",
		filters={"is_active": 1},
		fields=["name", "type_name", "type_code", "category", "default_uom", "sort_order", "size_split_policy", "is_shared"],
		order_by="sort_order asc, type_name asc",
		limit_page_length=200,
	)
	existing_records = frappe.get_all(
		"Accessory Record",
		filters={"production_order": production_order, "is_closed": 0},
		fields=[
			"name",
			"accessory_type",
			"spec_note",
			"batch_no",
			"doc_qty",
			"received_qty",
			"qc_status",
			"trim_card_status",
			"lifecycle_status",
		],
		order_by="creation asc",
		limit_page_length=200,
	)
	return {
		"po": snap,
		"accessory_types": types,
		"existing_records": existing_records,
		"shared_records": get_shared_records_for_po(production_order, receipt_name),
	}


def get_shared_records_for_po(production_order: str, receipt_name: str | None = None) -> list[dict]:
	"""多款共用 records already received for this style on another receipt.

	When style A's receipt shares e.g. 吊牌 with styles B and C, confirming it creates
	Accessory Records for B and C too. A new receipt for B shows those as locked rows
	with their allocated quantities, so only B's own accessories are entered.
	"""
	rows = frappe.get_all(
		"Accessory Record",
		filters={"production_order": production_order, "is_shared": 1, "is_closed": 0},
		fields=[
			"name",
			"accessory_type",
			"uom",
			"spec_note",
			"doc_qty",
			"received_qty",
			"shared_styles",
			"shared_total_qty",
			"source_receipt",
			"receipt_date",
		],
		order_by="creation asc",
		limit_page_length=200,
	)
	return [row for row in rows if not receipt_name or row.get("source_receipt") != receipt_name]


def clean_custom_type_name(type_name: str | None) -> str:
	"""Trim and collapse whitespace in an operator-entered accessory name."""
	return " ".join(str(type_name or "").split())[:60]


@frappe.whitelist()
def create_custom_accessory_type(type_name: str) -> dict:
	"""收辅料「其它」: create (or reuse) an accessory type with an operator-chosen name."""
	frappe.has_permission("Accessory Receipt", "create", throw=True)
	name = clean_custom_type_name(type_name)
	if not name:
		frappe.throw(_("请填写辅料名称"))
	if name in ("其它", "其他"):
		frappe.throw(_("请填写具体的辅料名称"))
	fields = ["name", "type_name", "type_code", "category", "default_uom", "sort_order", "size_split_policy", "is_shared", "is_active"]
	existing = frappe.db.get_value("Accessory Type", name, fields, as_dict=True)
	if existing:
		if not int(existing.get("is_active") or 0):
			frappe.db.set_value("Accessory Type", name, "is_active", 1)
			existing["is_active"] = 1
		return existing
	doc = frappe.get_doc(
		{
			"doctype": "Accessory Type",
			"type_name": name,
			"type_code": CUSTOM_ACCESSORY_TYPE_CODE,
			"category": CUSTOM_ACCESSORY_CATEGORY,
			"default_uom": "PCS",
			"sort_order": CUSTOM_ACCESSORY_SORT_ORDER,
			"size_split_policy": "不分码",
			"is_shared": 0,
			"is_active": 1,
		}
	).insert(ignore_permissions=True)
	return {field: doc.get(field) for field in fields}


@frappe.whitelist()
def confirm_receipt(name: str) -> dict:
	if not can_supervise(frappe.get_roles()):
		frappe.throw(_("仅辅料仓库主管可执行确认接收"), frappe.PermissionError)

	frappe.db.sql("SELECT name FROM `tabAccessory Receipt` WHERE name = %s FOR UPDATE", (name,))
	doc = frappe.get_doc("Accessory Receipt", name)
	doc.check_permission("write")

	if doc.receipt_status != RECEIPT_DRAFT:
		frappe.throw(_("该接收单已确认过，请勿重复生成辅料记录"))

	if not (doc.items or []):
		frappe.throw(_("请至少勾选并填写一项辅料明细"))

	snap = fetch_po_snapshot(doc.production_order)
	created_or_updated: list[str] = []

	for row in doc.items:
		row_doc_qty = int(row.doc_qty or 0)
		size_rows = _json_list(row.size_qtys_json)
		use_breakdown = bool(int(row.get("use_category_breakdown") or 0))
		cat_rows: list[dict] = []
		if use_breakdown:
			try:
				cat_rows, row_rec_qty = validate_category_breakdown(
					_json_list(row.get("category_breakdown_json")),
					require_non_empty=bool(row_doc_qty > 0),
				)
			except ValueError as exc:
				frappe.throw(_("第 {0} 行【{1}】：{2}").format(row.idx, row.accessory_type, str(exc)))
		else:
			row_rec_qty = size_total(size_rows) if row.size_split == "分码" else int(row.received_qty or 0)
			if row.size_split == "分码" and not size_rows and row_doc_qty > 0:
				frappe.throw(_("第 {0} 行【{1}】尚未填写分码数量，不能确认接收").format(row.idx, row.accessory_type))
		spec = (row.spec_note or "").strip()

		if row.shared_receipt:
			styles = _json_list(row.shared_styles_json)
			total = int(row.shared_total_qty or 0)
			if not styles or total <= 0:
				frappe.throw(_("第 {0} 行多款共用信息不完整").format(row.idx))
			allocations = normalized_allocations(total, styles)
			doc_allocations = allocate_by_order_qty(int(row.doc_qty or 0) or total, styles)
			group = frappe.generate_hash(length=10)
			label = "、".join(
				sorted(
					{
						(s.get("style_no") or s.get("production_order"))
						for s, qty in zip(styles, allocations, strict=True)
						if qty > 0 and (s.get("style_no") or s.get("production_order"))
					}
				)
			)
			for style_row, qty, doc_qty in zip(styles, allocations, doc_allocations, strict=True):
				if qty <= 0:
					continue
				style_po = style_row.get("production_order")
				style_snap = fetch_po_snapshot(style_po)
				acc_cat = frappe.db.get_value("Accessory Type", row.accessory_type, "category") or ""
				existing_name = None
				candidates = frappe.get_all(
					"Accessory Record",
					filters={
						"production_order": style_po,
						"accessory_type": row.accessory_type,
						"received_qty": 0,
						"is_closed": 0,
					},
					fields=["name", "spec_note"],
					order_by="creation asc",
					limit_page_length=20,
				)
				for cand in candidates:
					if (cand.get("spec_note") or "").strip() == spec:
						existing_name = cand["name"]
						break
				if existing_name:
					rec = frappe.get_doc("Accessory Record", existing_name)
					rec.source_receipt = doc.name
					rec.receipt_date = doc.receipt_date or frappe.utils.today()
					rec.doc_qty = doc_qty
					rec.received_qty = qty
					rec.size_qtys_json = ""
					rec.category_breakdown_json = ""
					rec.qc_status = QC_PENDING
					rec.is_shared = 1
					rec.shared_group = group
					rec.shared_styles = label
					rec.shared_total_qty = total
					rec.remarks = _("与 {0} 共用，总数 {1}").format(label, total)
					rec.flags.allow_system_sync = True
					rec.save(ignore_permissions=True)
					if not row.accessory_record or style_po == doc.production_order:
						row.accessory_record = rec.name
					created_or_updated.append(rec.name)
					continue
				max_batch = frappe.db.sql(
					"""
					SELECT COALESCE(MAX(batch_no), 0)
					FROM `tabAccessory Record`
					WHERE production_order = %s AND accessory_type = %s
					FOR UPDATE
					""",
					(style_po, row.accessory_type),
				)[0][0]
				next_batch = int(max_batch or 0) + 1
				rec = frappe.get_doc(
					{
						"doctype": "Accessory Record",
						"production_order": style_po,
						"style_no": style_snap.get("style_no") or style_row.get("style_no") or "",
						"customer": style_snap.get("customer") or "",
						"factory": style_snap.get("factory") or "",
						"order_qty": int(style_snap.get("order_qty") or 0),
						"route_process": style_snap.get("route_process") or "",
						"delivery_date": style_snap.get("delivery_date"),
						"accessory_type": row.accessory_type,
						"accessory_category": acc_cat,
						"uom": row.uom or "PCS",
						"spec_note": spec,
						"batch_no": next_batch,
						"receipt_date": doc.receipt_date or frappe.utils.today(),
						"source_receipt": doc.name,
						"doc_qty": doc_qty,
						"received_qty": qty,
						"issued_qty": 0,
						"returned_qty": 0,
						"qc_status": QC_PENDING,
						"trim_card_status": TRIM_NOT_CREATED,
						"is_stocked": 0,
						"is_closed": 0,
						"is_shared": 1,
						"shared_group": group,
						"shared_styles": label,
						"shared_total_qty": total,
						"remarks": _("与 {0} 共用，总数 {1}").format(label, total),
					}
				)
				rec.flags.allow_system_sync = True
				rec.insert(ignore_permissions=True)
				if not row.accessory_record or style_po == doc.production_order:
					row.accessory_record = rec.name
				created_or_updated.append(rec.name)
			continue

		existing_unarrived = None
		if row_rec_qty > 0:
			candidates = frappe.get_all(
				"Accessory Record",
				filters={
					"production_order": doc.production_order,
					"accessory_type": row.accessory_type,
					"received_qty": 0,
					"is_closed": 0,
				},
				fields=["name", "spec_note"],
				order_by="creation asc",
				limit_page_length=20,
			)
			for cand in candidates:
				if (cand.get("spec_note") or "").strip() == spec:
					existing_unarrived = cand["name"]
					break

		if existing_unarrived:
			rec = frappe.get_doc("Accessory Record", existing_unarrived)
			rec.source_receipt = doc.name
			rec.receipt_date = doc.receipt_date
			if row_doc_qty > 0:
				rec.doc_qty = row_doc_qty
			rec.received_qty = row_rec_qty
			rec.uom = row.uom or rec.uom or "PCS"
			rec.size_qtys_json = json.dumps(size_rows, ensure_ascii=False) if (row.size_split == "分码" and size_rows) else ""
			rec.category_breakdown_json = json.dumps(cat_rows, ensure_ascii=False) if (use_breakdown and cat_rows) else ""
			rec.qc_status = QC_PENDING
			if row.remarks:
				rec.remarks = row.remarks
			rec.flags.allow_system_sync = True
			rec.save(ignore_permissions=True)
			row.accessory_record = rec.name
			created_or_updated.append(rec.name)
			continue

		max_batch = frappe.db.sql(
			"""
			SELECT COALESCE(MAX(batch_no), 0)
			FROM `tabAccessory Record`
			WHERE production_order = %s AND accessory_type = %s
			FOR UPDATE
			""",
			(doc.production_order, row.accessory_type),
		)[0][0]
		next_batch = int(max_batch or 0) + 1
		acc_cat = frappe.db.get_value("Accessory Type", row.accessory_type, "category") or ""

		rec = frappe.get_doc(
			{
				"doctype": "Accessory Record",
				"production_order": doc.production_order,
				"style_no": snap.get("style_no") or "",
				"customer": snap.get("customer") or "",
				"factory": snap.get("factory") or "",
				"order_qty": snap.get("order_qty") or 0,
				"route_process": snap.get("route_process") or "",
				"delivery_date": snap.get("delivery_date"),
				"accessory_type": row.accessory_type,
				"accessory_category": acc_cat,
				"uom": row.uom or "PCS",
				"spec_note": spec,
				"size_qtys_json": json.dumps(size_rows, ensure_ascii=False) if row.size_split == "分码" else "",
				"category_breakdown_json": json.dumps(cat_rows, ensure_ascii=False) if use_breakdown else "",
				"batch_no": next_batch,
				"receipt_date": doc.receipt_date or frappe.utils.today(),
				"source_receipt": doc.name,
				"doc_qty": row_doc_qty,
				"received_qty": row_rec_qty,
				"issued_qty": 0,
				"returned_qty": 0,
				"qc_status": QC_PENDING if row_rec_qty > 0 else QC_NOT_ARRIVED,
				"trim_card_status": TRIM_NOT_CREATED,
				"is_stocked": 0,
				"is_closed": 0,
				"remarks": row.remarks or "",
			}
		)
		rec.flags.allow_system_sync = True
		rec.insert(ignore_permissions=True)
		row.accessory_record = rec.name
		created_or_updated.append(rec.name)

	doc.receipt_status = RECEIPT_CONFIRMED
	doc.received_by = frappe.session.user
	doc.received_by_name = frappe.utils.get_fullname(frappe.session.user)
	doc.confirmed_on = frappe.utils.now_datetime()
	doc.flags.allow_workflow_transition = True
	doc.save()

	return {
		"doc": doc.as_dict(),
		"records": created_or_updated,
	}


@frappe.whitelist()
def get_size_run(run_name: str) -> list[dict]:
	frappe.has_permission("Accessory Size Run", "read", throw=True)
	doc = frappe.get_doc("Accessory Size Run", run_name)
	return [
		{"size": row.size, "sort_order": row.sort_order or idx * 10}
		for idx, row in enumerate(
			sorted(doc.sizes or [], key=lambda r: (r.sort_order or 0, r.idx or 0)), start=1
		)
	]


@frappe.whitelist()
def get_shared_style_options(txt: str = "", limit: int = 20) -> list[dict]:
	"""Production orders selectable for a shared hangtag/lanyard receipt."""
	frappe.has_permission("Production Order", "read", throw=True)
	txt = (txt or "").strip()
	limit = max(1, min(frappe.utils.cint(limit) or 20, 50))
	or_filters = None
	if txt:
		or_filters = [
			["name", "like", f"%{txt}%"],
			["style_no", "like", f"%{txt}%"],
		]
	return frappe.get_list(
		"Production Order",
		or_filters=or_filters,
		fields=["name", "style_no", "customer", "qty", "delivery_date"],
		order_by="modified desc",
		limit_page_length=limit,
	)
