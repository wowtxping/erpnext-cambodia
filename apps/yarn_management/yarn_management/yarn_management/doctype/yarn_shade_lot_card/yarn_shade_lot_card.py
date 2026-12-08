"""Controller, lightbox swatch validation, QA sign-off, and A4 PDF export for Yarn Shade Lot Card."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document

from yarn_management.domain.constants import (
	SHADE_CONFIRMED,
	SHADE_DRAFT,
	SHADE_PENDING,
	SHADE_RETURNED,
	SHADE_WAIT_QA,
)
from yarn_management.domain.workflow import can_yarn_qa, can_yarn_qc
from yarn_management.yarn_management.utils import fetch_po_snapshot, file_url_to_data_uri


def _latest_shade_card(production_order: str, color_name: str, *, for_update: bool = False) -> str | None:
	return frappe.db.get_value(
		"Yarn Shade Lot Card",
		{"production_order": production_order, "color_name": color_name},
		"name",
		order_by="creation desc, name desc",
		for_update=for_update,
	)


def _active_lot_records(production_order: str, color_name: str, *, for_update: bool = False) -> list[dict]:
	filters = {
		"production_order": production_order,
		"color_name": color_name,
		"is_closed": 0,
		"dye_lot": ["!=", ""],
	}
	records = frappe.qb.get_query(
		"Yarn Record",
		filters=filters,
		fields=["name", "dye_lot", "received_bags", "received_weight_kg", "composition_summary", "yarn_count"],
		order_by="creation asc, name asc",
		ignore_permissions=False,
		for_update=for_update,
	).run(as_dict=True)
	all_names = frappe.db.get_values(
		"Yarn Record", filters, "name", pluck=True, for_update=for_update,
	)
	if {rec["name"] for rec in records} != set(all_names):
		frappe.throw(_("需要读取该组的全部纱线批次才能更新缸差表"), frappe.PermissionError)
	return records


def _covers_active_records(doc: "YarnShadeLotCard", records: list[dict]) -> bool:
	covered = {row.yarn_record for row in doc.lots or []}
	return all(rec["name"] in covered for rec in records)


def _get_current_card_for_signing(name: str) -> tuple[YarnShadeLotCard, list[dict]]:
	doc = frappe.get_doc("Yarn Shade Lot Card", name)
	doc.check_permission("write")
	frappe.db.get_value("Production Order", doc.production_order, for_update=True)
	doc = frappe.get_doc("Yarn Shade Lot Card", name, for_update=True)
	latest = _latest_shade_card(doc.production_order, doc.color_name, for_update=True)
	active = _active_lot_records(doc.production_order, doc.color_name, for_update=True)
	if doc.name != latest or not _covers_active_records(doc, active):
		frappe.throw(_("缸差表未覆盖当前批次，请从纱线记录打开最新缸差表后重新对色"))
	return doc, active


def _sync_records_shade_status(name: str, records: list[dict], shade_status: str) -> None:
	for rec in records:
		frappe.db.set_value(
			"Yarn Record",
			rec["name"],
			{"shade_lot_card": name, "shade_card_status": shade_status, "requires_shade_card": 1},
		)


class YarnShadeLotCard(Document):
	def before_insert(self):
		if self.production_order and self.color_name and not self.lots:
			self._populate_lots(_active_lot_records(self.production_order, self.color_name))

	def validate(self):
		if self.production_order:
			snap = fetch_po_snapshot(self.production_order)
			self.style_no = snap.get("style_no") or ""
			self.customer = snap.get("customer") or ""

		prev = self.get_doc_before_save() if not self.is_new() else None
		if not self.flags.get("allow_card_transition"):
			if prev and prev.card_status in (SHADE_WAIT_QA, SHADE_CONFIRMED):
				frappe.throw(_("已签名的缸差对色表不能直接修改，请使用 QA 审核操作"), frappe.PermissionError)
			if self.card_status and self.card_status != (prev.card_status if prev else SHADE_DRAFT):
				frappe.throw(_("请使用专用操作更新缸差对色表状态"), frappe.PermissionError)

		seen_records = set()
		for row in self.lots or []:
			if not row.yarn_record or row.yarn_record in seen_records:
				frappe.throw(_("缸差对色表中的纱线记录不能为空或重复"))
			seen_records.add(row.yarn_record)
			frappe.has_permission("Yarn Record", "read", row.yarn_record, throw=True)
			rec = frappe.db.get_value(
				"Yarn Record",
				row.yarn_record,
				[
					"production_order", "color_name", "dye_lot", "received_bags",
					"received_weight_kg", "composition_summary", "yarn_count",
				],
				as_dict=True,
			)
			if (
				not rec
				or rec.get("production_order") != self.production_order
				or (rec.get("color_name") or "").strip().casefold() != (self.color_name or "").strip().casefold()
				or not (rec.get("dye_lot") or "").strip()
			):
				frappe.throw(_("缸差对色表只能包含本生产单同色且有缸号的纱线记录"))
			row.dye_lot = rec["dye_lot"]
			row.received_bags = int(rec.get("received_bags") or 0)
			row.received_weight_kg = round(float(rec.get("received_weight_kg") or 0.0), 2)
			if not self.composition_summary:
				self.composition_summary = rec.get("composition_summary") or ""
			if not self.yarn_count:
				self.yarn_count = rec.get("yarn_count") or ""

		if not self.card_status:
			self.card_status = SHADE_DRAFT

	def _populate_lots(self, records: list[dict]) -> None:
		for idx, rec in enumerate(records):
			self.append(
				"lots",
				{
					"yarn_record": rec["name"],
					"dye_lot": rec.get("dye_lot") or "",
					"received_bags": int(rec.get("received_bags") or 0),
					"received_weight_kg": round(float(rec.get("received_weight_kg") or 0.0), 2),
					"is_reference_lot": 1 if idx == 0 else 0,
				},
			)
			if not self.composition_summary:
				self.composition_summary = rec.get("composition_summary") or ""
			if not self.yarn_count:
				self.yarn_count = rec.get("yarn_count") or ""


@frappe.whitelist()
def get_multi_lot_candidates(production_order: str) -> list[dict]:
	frappe.has_permission("Production Order", "read", production_order, throw=True)
	frappe.has_permission("Yarn Record", "read", throw=True)
	recs = frappe.get_list(
		"Yarn Record",
		filters={"production_order": production_order, "is_closed": 0},
		fields=["color_name", "dye_lot"],
		order_by="creation asc",
		limit_page_length=0,
	)
	by_color: dict[str, dict] = {}
	for r in recs:
		c = (r.get("color_name") or "").strip()
		lot = (r.get("dye_lot") or "").strip()
		if c and lot:
			bucket = by_color.setdefault(c.casefold(), {"color_name": c, "lots_by_key": {}})
			bucket["lots_by_key"].setdefault(lot.casefold(), lot)

	result = []
	for bucket in by_color.values():
		color = bucket["color_name"]
		lots = sorted(bucket["lots_by_key"].values())
		if len(lots) >= 2:
			existing_card = _latest_shade_card(production_order, color)
			if existing_card and not frappe.has_permission("Yarn Shade Lot Card", "read", existing_card):
				existing_card = None
			result.append({"color_name": color, "lots": lots, "existing_card": existing_card or ""})
	return result


@frappe.whitelist()
def get_or_create_shade_card(production_order: str, color_name: str = "") -> str:
	frappe.has_permission("Production Order", "read", production_order, throw=True)
	color_name = (color_name or "").strip()
	if not color_name:
		cands = get_multi_lot_candidates(production_order)
		if not cands:
			frappe.throw(_("该生产单暂未发现同颜色多缸号纱线，无需制作缸差表"))
		color_name = cands[0]["color_name"]

	# Serialize revision selection and re-read the current lots after acquiring the lock.
	frappe.db.get_value("Production Order", production_order, for_update=True)
	records = _active_lot_records(production_order, color_name, for_update=True)
	existing = _latest_shade_card(production_order, color_name, for_update=True)
	if existing:
		current = frappe.get_doc("Yarn Shade Lot Card", existing, for_update=True)
		current.check_permission("read")
		if _covers_active_records(current, records):
			return existing

	if len({row["dye_lot"] for row in records}) < 2:
		frappe.throw(_("该生产单暂未发现同颜色多缸号纱线，无需制作缸差表"))

	doc = frappe.get_doc(
		{
			"doctype": "Yarn Shade Lot Card",
			"production_order": production_order,
			"color_name": color_name,
		}
	)
	doc._populate_lots(records)
	doc.insert()
	_sync_records_shade_status(doc.name, records, SHADE_PENDING)
	return doc.name


@frappe.whitelist()
def submit_shade_card(name: str, signature_url: str, signer_name: str = "") -> dict:
	doc, records = _get_current_card_for_signing(name)

	if not can_yarn_qc(frappe.get_roles()):
		frappe.throw(_("仅纱线 QC 或仓库主管可提交缸差对色表"), frappe.PermissionError)
	if doc.card_status not in (SHADE_DRAFT, SHADE_RETURNED):
		frappe.throw(_("当前状态为【{0}】，不可重复提交").format(doc.card_status))

	distinct_lots = {r.dye_lot for r in (doc.lots or []) if (r.dye_lot or "").strip()}
	if len(distinct_lots) < 2:
		frappe.throw(_("缸差表至少需要包含 2 个不同缸号进行合织对比"))
	if not (doc.lightbox_photo or "").strip():
		frappe.throw(_("请先将各缸织片放到灯箱下拍照并上传"))
	if not (doc.gray_scale_grade or "").strip():
		frappe.throw(_("请选择灯箱灰度色卡评级"))
	if not (doc.shade_conclusion or "").strip():
		frappe.throw(_("请选择缸差对色结论"))
	if not int(doc.swatch_retained or 0):
		frappe.throw(_("必须勾选【合织缸片实物已留存】后才能提交"))

	sig = (signature_url or "").strip()
	if not sig:
		frappe.throw(_("QC 提交必须先完成签名"))

	doc.qc_signature = sig
	doc.qc_signed_by = frappe.session.user
	doc.qc_signed_by_name = (signer_name or "").strip() or frappe.utils.get_fullname(frappe.session.user)
	doc.qc_signed_on = frappe.utils.now_datetime()
	doc.card_status = SHADE_WAIT_QA
	doc.return_reason = ""
	doc.flags.allow_card_transition = True
	doc.save()

	_sync_records_shade_status(doc.name, records, SHADE_WAIT_QA)
	return doc.as_dict()


@frappe.whitelist()
def qa_confirm_shade_card(
	name: str,
	action: str,
	signature_url: str = "",
	qa_remarks: str = "",
	signer_name: str = "",
) -> dict:
	doc, records = _get_current_card_for_signing(name)

	if not can_yarn_qa(frappe.get_roles()):
		frappe.throw(_("仅 QA 审核人员或主管可执行缸差表确认"), frappe.PermissionError)
	if doc.card_status != SHADE_WAIT_QA:
		frappe.throw(_("仅【待QA确认】状态的缸差表可执行审核"))

	action = (action or "").strip()
	remarks = (qa_remarks or "").strip()
	if action == "退回":
		if not remarks:
			frappe.throw(_("退回重拍必须填写退回原因"))
		doc.card_status = SHADE_RETURNED
		doc.return_reason = remarks
		doc.qa_remarks = remarks
		doc.qc_signature = ""
		doc.qc_signed_by = ""
		doc.qc_signed_by_name = ""
		doc.qc_signed_on = None
		doc.qa_signature = ""
		doc.qa_signed_by = ""
		doc.qa_signed_by_name = ""
		doc.qa_signed_on = None
		doc.flags.allow_card_transition = True
		doc.save()
		_sync_records_shade_status(doc.name, records, SHADE_PENDING)
		return doc.as_dict()

	if action != "确认":
		frappe.throw(_("无效操作: {0}").format(action))

	sig = (signature_url or "").strip()
	if not sig:
		frappe.throw(_("QA 确认必须完成签名"))

	doc.qa_signature = sig
	doc.qa_signed_by = frappe.session.user
	doc.qa_signed_by_name = (signer_name or "").strip() or frappe.utils.get_fullname(frappe.session.user)
	doc.qa_signed_on = frappe.utils.now_datetime()
	doc.qa_remarks = remarks
	doc.card_status = SHADE_CONFIRMED
	doc.flags.allow_card_transition = True
	doc.save()

	_sync_records_shade_status(doc.name, records, SHADE_CONFIRMED)
	return doc.as_dict()


@frappe.whitelist()
def download_shade_card_pdf(name: str) -> None:
	from frappe.utils.pdf import get_pdf

	doc = frappe.get_doc("Yarn Shade Lot Card", name)
	doc.check_permission("read")

	img_map: dict[str, str] = {}
	for url in (doc.lightbox_photo, doc.qc_signature, doc.qa_signature):
		if url and url not in img_map:
			img_map[url] = file_url_to_data_uri(url)

	body_html = frappe.render_template(
		"yarn_management/yarn_management/print_format/yarn_shade_lot_card_a4/yarn_shade_lot_card_a4.html",
		{"doc": doc, "img_map": img_map},
	)
	full_html = (
		'<!DOCTYPE html><html><head><meta charset="utf-8">'
		f"<title>{frappe.utils.escape_html(doc.name)}</title>"
		f"</head><body>{body_html}</body></html>"
	)
	pdf_bytes = get_pdf(
		full_html,
		options={
			"page-size": "A4",
			"orientation": "Portrait",
			"margin-top": "8mm",
			"margin-right": "8mm",
			"margin-bottom": "8mm",
			"margin-left": "8mm",
			"encoding": "UTF-8",
		},
	)
	frappe.local.response.filename = f"{doc.name}.pdf"
	frappe.local.response.filecontent = pdf_bytes
	frappe.local.response.type = "pdf"
