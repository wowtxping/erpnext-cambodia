from __future__ import annotations

import os
import pathlib
import sys
import tempfile
import types
import unittest
from unittest import mock

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))


class _FakeDict(dict):
	def __getattr__(self, name):
		try:
			return self[name]
		except KeyError as exc:
			raise AttributeError(name) from exc

	def __setattr__(self, name, value):
		self[name] = value


def _make_fake_frappe():
	fake_frappe = types.ModuleType("frappe")
	fake_frappe._ = lambda msg: msg
	fake_frappe.PermissionError = type("PermissionError", (Exception,), {})
	fake_frappe.ValidationError = type("ValidationError", (Exception,), {})
	fake_frappe.db = mock.Mock()
	fake_frappe.session = types.SimpleNamespace(user="test@example.com")
	fake_frappe.utils = types.SimpleNamespace(
		today=lambda: "2026-12-01",
		now_datetime=lambda: "2026-12-01 12:00:00",
		get_fullname=lambda u: u,
		cint=lambda v: int(v or 0),
		flt=lambda v: float(v or 0),
	)

	def _throw(msg, exc=None):
		raise (exc or fake_frappe.ValidationError)(msg)

	fake_frappe.throw = _throw
	fake_frappe.whitelist = lambda *a, **kw: (lambda fn: fn)
	fake_frappe.get_roles = mock.Mock(return_value=[])
	fake_frappe.has_permission = mock.Mock(return_value=True)
	fake_frappe.get_all = mock.Mock(return_value=[])
	fake_frappe.get_list = mock.Mock(return_value=[])
	fake_frappe.get_doc = mock.Mock()

	fake_model = types.ModuleType("frappe.model")
	fake_document = types.ModuleType("frappe.model.document")

	class FakeDocument:
		def __init__(self, *args, **kwargs):
			self.flags = _FakeDict()

		def get(self, key, default=None):
			return getattr(self, key, default)

		def set(self, key, value):
			setattr(self, key, value)

	fake_document.Document = FakeDocument
	fake_model.document = fake_document
	fake_frappe.model = fake_model
	return fake_frappe


_BOOT_FRAPPE = _make_fake_frappe()
with mock.patch.dict(
	sys.modules,
	{
		"frappe": _BOOT_FRAPPE,
		"frappe.model": _BOOT_FRAPPE.model,
		"frappe.model.document": _BOOT_FRAPPE.model.document,
	},
):
	from accessories_management.accessories_management import utils as utils_mod  # noqa: E402
	from accessories_management.accessories_management.doctype.accessory_issue import (  # noqa: E402
		accessory_issue as issue_mod,
	)
	from accessories_management.accessories_management.doctype.accessory_quality_inspection import (  # noqa: E402
		accessory_quality_inspection as qi_mod,
	)
	from accessories_management.accessories_management.doctype.accessory_record import (  # noqa: E402
		accessory_record as record_mod,
	)
	from accessories_management.accessories_management.doctype.accessory_return import (  # noqa: E402
		accessory_return as return_mod,
	)
	from accessories_management.accessories_management.doctype.accessory_trim_card import (  # noqa: E402
		accessory_trim_card as trim_mod,
	)
	from accessories_management import api as api_mod  # noqa: E402


class TestFileUrlToDataUriSecurity(unittest.TestCase):
	def test_data_uri_whitelist(self):
		self.assertEqual(utils_mod.file_url_to_data_uri("data:text/html,<script>alert(1)</script>"), "")
		self.assertEqual(utils_mod.file_url_to_data_uri("data:image/svg+xml;base64,PHN2Zz4="), "")
		valid_png = "data:image/PNG;base64,iVBORw0KGgo="
		self.assertEqual(utils_mod.file_url_to_data_uri(valid_png), valid_png)

	def test_private_file_requires_file_doc_read_permission(self):
		with tempfile.TemporaryDirectory() as tmpdir:
			priv_dir = os.path.join(tmpdir, "private", "files")
			pub_dir = os.path.join(tmpdir, "public", "files")
			os.makedirs(priv_dir, exist_ok=True)
			os.makedirs(pub_dir, exist_ok=True)
			secret_path = os.path.join(priv_dir, "secret.jpg")
			with open(secret_path, "wb") as fh:
				fh.write(b"\xff\xd8\xff\xe0TEST")
			html_path = os.path.join(pub_dir, "bad.html")
			with open(html_path, "wb") as fh:
				fh.write(b"<html>bad</html>")

			fake_frappe = _make_fake_frappe()
			fake_frappe.get_site_path = lambda *parts: os.path.join(tmpdir, *parts)

			# Case 1: no read permission on File doc -> ""
			file_doc_denied = mock.Mock()
			file_doc_denied.has_permission.return_value = False
			fake_frappe.get_all.return_value = [{"name": "FILE-001"}]
			fake_frappe.get_doc.return_value = file_doc_denied

			with mock.patch.object(utils_mod, "frappe", fake_frappe):
				self.assertEqual(utils_mod.file_url_to_data_uri("/private/files/secret.jpg?v=1"), "")
				fake_frappe.get_all.assert_called_with(
					"File", filters={"file_url": "/private/files/secret.jpg"}, fields=["name"], limit=1
				)
				# Non-image public file also blocked
				self.assertEqual(utils_mod.file_url_to_data_uri("/files/bad.html"), "")

			# Case 2: missing File doc -> ""
			fake_frappe.get_all.return_value = []
			with mock.patch.object(utils_mod, "frappe", fake_frappe):
				self.assertEqual(utils_mod.file_url_to_data_uri("/private/files/secret.jpg"), "")

			# Case 3: permitted File doc + image mime -> base64 data URI
			file_doc_ok = mock.Mock()
			file_doc_ok.has_permission.return_value = True
			fake_frappe.get_all.return_value = [{"name": "FILE-001"}]
			fake_frappe.get_doc.return_value = file_doc_ok
			with mock.patch.object(utils_mod, "frappe", fake_frappe):
				uri = utils_mod.file_url_to_data_uri("/private/files/secret.jpg")
				self.assertTrue(uri.startswith("data:image/jpeg;base64,"))


class TestPrintFormatSecurity(unittest.TestCase):
	def test_trim_card_print_format_has_no_raw_url_fallbacks_and_escapes_fields(self):
		html_path = (
			APP_ROOT
			/ "accessories_management"
			/ "accessories_management"
			/ "print_format"
			/ "accessory_trim_card_a4"
			/ "accessory_trim_card_a4.html"
		)
		text = html_path.read_text(encoding="utf-8")
		self.assertNotIn("or row.photo", text)
		self.assertNotIn("or doc.supervisor_signature", text)
		self.assertNotIn("or doc.qa_signature", text)
		for expr in ("doc.name | e", "doc.qa_remarks | e", "(row.spec_note or \"标准\") | e"):
			self.assertIn(expr, text)


class TestWorkflowGuardsAndFixes(unittest.TestCase):
	def test_accessory_record_blocks_direct_system_field_mutation(self):
		fake_frappe = _make_fake_frappe()
		fake_frappe.get_roles.return_value = ["Accessories QC"]
		fake_frappe.session.user = "qc@example.com"

		prev = _FakeDict(
			qc_status="待检验",
			trim_card_status="未制卡",
			shelf_location="",
			lifecycle_status="待质检",
			is_stocked=0,
			received_qty=100,
			issued_qty=0,
			returned_qty=0,
			current_stock_qty=100,
			is_closed=0,
		)
		doc = record_mod.AccessoryRecord()
		doc.flags = _FakeDict()
		doc.is_new = lambda: False
		doc.get_doc_before_save = lambda: prev
		doc.production_order = ""
		doc.accessory_type = ""
		doc.accessory_category = ""
		doc.doc_qty = 100
		doc.received_qty = 100
		doc.issued_qty = 0
		doc.returned_qty = 0
		doc.current_stock_qty = 100
		doc.qc_status = "合格"  # direct mutation attempt
		doc.trim_card_status = "未制卡"
		doc.shelf_location = ""
		doc.lifecycle_status = "待质检"
		doc.is_stocked = 0
		doc.is_closed = 0

		with mock.patch.object(record_mod, "frappe", fake_frappe):
			with self.assertRaises(fake_frappe.PermissionError):
				doc.validate()

		doc.flags.allow_system_sync = True
		with mock.patch.object(record_mod, "frappe", fake_frappe):
			doc.validate()

	def test_issue_and_return_reject_duplicate_rows_and_frozen_states(self):
		fake_frappe = _make_fake_frappe()
		fake_frappe.get_roles.return_value = ["Accessories Warehouse Supervisor"]
		fake_frappe.db.get_value.return_value = {
			"accessory_type": "主唛",
			"shelf_location": "A-1",
			"current_stock_qty": 100,
			"issued_qty": 50,
			"uom": "PCS",
			"production_order": "PO-1",
		}

		issue_doc = issue_mod.AccessoryIssue()
		issue_doc.flags = _FakeDict()
		issue_doc.is_new = lambda: True
		issue_doc.production_order = ""
		issue_doc.work_group = "A"
		issue_doc.issue_status = "草稿"
		issue_doc.items = [
			_FakeDict(accessory_record="ACC-1"),
			_FakeDict(accessory_record="ACC-1"),
		]
		with mock.patch.object(issue_mod, "frappe", fake_frappe):
			with self.assertRaises(fake_frappe.ValidationError):
				issue_doc.validate()

		# Freeze 在途 (in transit) without allow_workflow_transition
		issue_doc.is_new = lambda: False
		issue_doc.get_doc_before_save = lambda: _FakeDict(issue_status="在途")
		issue_doc.items = []
		with mock.patch.object(issue_mod, "frappe", fake_frappe):
			with self.assertRaises(fake_frappe.PermissionError):
				issue_doc.validate()

		# Direct jump to ISSUE_SIGNED without allow_workflow_transition
		issue_doc.get_doc_before_save = lambda: _FakeDict(issue_status="草稿")
		issue_doc.issue_status = "已签收"
		with mock.patch.object(issue_mod, "frappe", fake_frappe):
			with self.assertRaises(fake_frappe.PermissionError):
				issue_doc.validate()

		# Direct jump 草稿 -> 在途 skips the stock deduction, so it is blocked too
		issue_doc.issue_status = "在途"
		with mock.patch.object(issue_mod, "frappe", fake_frappe):
			with self.assertRaises(fake_frappe.PermissionError):
				issue_doc.validate()

		# Return duplicate & WAIT_SIGN freeze
		ret_doc = return_mod.AccessoryReturn()
		ret_doc.flags = _FakeDict()
		ret_doc.is_new = lambda: True
		ret_doc.production_order = ""
		ret_doc.work_group = "A"
		ret_doc.return_status = "草稿"
		ret_doc.items = [
			_FakeDict(accessory_record="ACC-1", shelf_location="A-1"),
			_FakeDict(accessory_record="ACC-1", shelf_location="A-1"),
		]
		with mock.patch.object(return_mod, "frappe", fake_frappe):
			with self.assertRaises(fake_frappe.ValidationError):
				ret_doc.validate()

	def test_trim_card_freezes_wait_qa_and_child_photos(self):
		fake_frappe = _make_fake_frappe()
		fake_frappe.get_roles.return_value = ["Accessories Warehouse Supervisor"]

		prev = _FakeDict(
			production_order="PO-1",
			card_status="待QA确认",
			card_version=1,
			supervisor_signature="/files/sup.jpg",
			supervisor_signed_by="u1",
			supervisor_signed_by_name="Sup",
			supervisor_signed_on="2026-12-01",
			qa_signature="",
			qa_signed_by="",
			qa_signed_by_name="",
			qa_signed_on="",
			qa_remarks="",
			return_reason="",
			remarks="",
			items=[_FakeDict(name="ROW-1", accessory_record="ACC-1", photo="/files/p1.jpg", remarks="")],
		)
		card = trim_mod.AccessoryTrimCard()
		card.flags = _FakeDict()
		card.is_new = lambda: False
		card.get_doc_before_save = lambda: prev
		card.production_order = "PO-1"
		card.card_status = "待QA确认"
		card.items = [_FakeDict(name="ROW-1", accessory_record="ACC-1", photo="/files/p2.jpg", remarks="")]

		with mock.patch.object(trim_mod, "frappe", fake_frappe):
			with self.assertRaises(fake_frappe.PermissionError):
				card.validate()

		# Also block child photo edit on TRIM_CONFIRMED
		prev.card_status = "已确认"
		card.card_status = "已确认"
		with mock.patch.object(trim_mod, "frappe", fake_frappe):
			with self.assertRaises(fake_frappe.PermissionError):
				card.validate()

	def test_get_or_create_inspection_blocks_approved_or_stocked_and_preserves_defective_shelf(self):
		fake_frappe = _make_fake_frappe()
		fake_frappe.db.get_value.side_effect = [
			None,  # existing draft/wait_qa
			{
				"name": "ACC-1",
				"qc_status": "合格",
				"is_closed": 0,
				"is_stocked": 1,
				"issued_qty": 0,
				"latest_inspection": "AQI-001",
			},
		]
		with mock.patch.object(qi_mod, "frappe", fake_frappe):
			res = qi_mod.get_or_create_inspection("ACC-1")
			self.assertEqual(res, "AQI-001")
			fake_frappe.get_doc.assert_not_called()

		# Re-inspection draft on QC_FAIL must NOT clear shelf_location out of 不合格辅料柜
		rec_doc = mock.Mock()
		rec_doc.flags = _FakeDict()
		rec_doc.shelf_location = "不合格辅料柜"
		rec_doc.is_stocked = 0
		fake_frappe2 = _make_fake_frappe()
		fake_frappe2.db.exists.side_effect = lambda dt, name=None: dt in ("Accessory Record", "DocType")
		fake_frappe2.get_doc.return_value = rec_doc
		fake_frappe2.get_all.return_value = ["ATCI-1"]
		with mock.patch.object(qi_mod, "frappe", fake_frappe2):
			qi_mod._sync_record_qc("ACC-1", "草稿", "AQI-002")
		self.assertEqual(rec_doc.shelf_location, "不合格辅料柜")
		self.assertTrue(rec_doc.flags.allow_system_sync)
		fake_frappe2.db.set_value.assert_called_once_with(
			"Accessory Trim Card Item", "ATCI-1", "qc_status", "草稿", update_modified=False
		)

	def test_delete_inspection_defect_removes_child_rows_with_same_item_no(self):
		fake_frappe = _make_fake_frappe()
		fake_frappe.get_roles.return_value = ["Accessories QC"]
		row_p1 = _FakeDict(name="ROW-1", is_child=0, item_no=1)
		row_c1 = _FakeDict(name="ROW-2", is_child=1, item_no=1)
		row_p2 = _FakeDict(name="ROW-3", is_child=0, item_no=2)

		insp_doc = _FakeDict(
			name="AQI-1",
			inspection_status="草稿",
			defect_log=[row_p1, row_c1, row_p2],
			lot_qty=100,
			sample_size=20,
			aql_sample_size=20,
			ac_major=1,
			re_major=2,
			ac_minor=3,
			re_minor=4,
			critical_count=0,
			major_count=0,
			minor_count=0,
		)
		insp_doc.set = mock.Mock()
		insp_doc.save = mock.Mock()
		insp_doc.check_permission = mock.Mock()
		fake_frappe.get_doc.return_value = insp_doc
		fake_frappe.db.exists.return_value = False

		with mock.patch.object(api_mod, "frappe", fake_frappe):
			api_mod.delete_inspection_defect("AQI-1", "ROW-1")

		insp_doc.set.assert_called_once_with("defect_log", [row_p2])
		insp_doc.save.assert_called_once()


if __name__ == "__main__":
	unittest.main()
