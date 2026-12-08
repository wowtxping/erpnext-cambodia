import base64
import importlib.util
import json
import struct
import sys
import types
import unittest
import zlib
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch


APP_DIR = Path(__file__).resolve().parents[1]
CONTROLLER = (
	APP_DIR / "knitwear_shipping/knitwear_shipping/doctype/export_truck_dispatch/export_truck_dispatch.py"
)
if str(APP_DIR) not in sys.path:
	sys.path.insert(0, str(APP_DIR))


class ValidationError(Exception):
	pass


class PermissionError(Exception):
	pass


class TimestampMismatchError(Exception):
	pass


class NotFoundError(Exception):
	pass


class Fields(dict):
	__getattr__ = dict.__getitem__
	__setattr__ = dict.__setitem__


class MockDocument:
	def __init__(self, **fields):
		self.__dict__.update(fields)
		self.flags = Fields()
		self.denied = set()
		self.saved = 0

	def get(self, field):
		return getattr(self, field, None)

	def get_doc_before_save(self):
		return self.get("before")

	def append(self, field, values):
		self.get(field).append(Fields(values))

	def check_permission(self, action):
		if action in self.denied:
			raise PermissionError(action)

	def save(self):
		self.validate()
		self.saved += 1


def make_signature(tone):
	def chunk(kind, payload):
		return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload))

	png = (
		b"\x89PNG\r\n\x1a\n"
		+ chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0))
		+ chunk(b"IDAT", zlib.compress(bytes([0, tone, tone, tone, 255])))
		+ chunk(b"IEND", b"")
	)
	return "data:image/png;base64," + base64.b64encode(png).decode("ascii")


class DispatchLifecycleTests(unittest.TestCase):
	def setUp(self):
		self.roles = ["Shipping User"]
		self.loads = []
		self.pdf = ""
		self.order = MockDocument(
			name="SO-10", style_no="STYLE-1", customer="Exporter <A>", po_no="PO-52", qty=121
		)
		self.frappe = types.ModuleType("frappe")
		self.frappe._ = lambda text: text
		self.frappe.get_roles = lambda: self.roles
		self.frappe.get_doc = self.get_doc
		self.frappe.get_cached_value = lambda *args: "Operator"
		self.frappe.throw = self.throw
		self.frappe.whitelist = lambda *, methods: lambda function: function
		self.frappe.session = types.SimpleNamespace(user="operator@example.invalid")
		self.frappe.local = types.SimpleNamespace(response=Fields())
		self.frappe.has_permission = lambda *args, **kwargs: True
		self.frappe.PermissionError = PermissionError
		self.frappe.TimestampMismatchError = TimestampMismatchError
		self.frappe.DoesNotExistError = NotFoundError
		utils = types.ModuleType("frappe.utils")
		utils.get_datetime = datetime.fromisoformat
		utils.now_datetime = lambda: datetime(2026, 11, 27, 9)
		utils.nowdate = lambda: "2026-11-27"
		utils_pdf = types.ModuleType("frappe.utils.pdf")
		utils_pdf.get_pdf = self.record_pdf
		model_document = types.ModuleType("frappe.model.document")
		model_document.Document = MockDocument

		modules = patch.dict(sys.modules, {
			"frappe": self.frappe,
			"frappe.model.document": model_document,
			"frappe.utils": utils,
			"frappe.utils.pdf": utils_pdf,
		})
		modules.start()
		self.addCleanup(modules.stop)
		spec = importlib.util.spec_from_file_location("test_dispatch_controller", CONTROLLER)
		self.api = importlib.util.module_from_spec(spec)
		spec.loader.exec_module(self.api)
		self.doc = self.api.ExportTruckDispatch(
			name="ETD-2026-00001",
			status="Draft",
			current_revision=0,
			voucher_number="",
			modified="2026-11-27 08:30:00",
			dispatch_date="2026-11-27",
			carrier_name="Carrier & Co",
			carrier_email="",
			truck_count=2,
			shipped_on=None,
			invoice_number=None,
			invoice_received_on=None,
			freight_paid_on=None,
			revisions=[],
			lines=[Fields(name="row-1", production_order="SO-10", export_po="", actual_cartons=0,
				actual_pieces=0, planned_cartons=10, planned_pieces=115)],
		)
		self.signature = make_signature(0)

	def get_doc(self, doctype, name, *, for_update=False, check_permission=None):
		self.loads.append((doctype, name, for_update))
		doc = self.order if doctype == "Production Order" else self.doc
		if check_permission:
			doc.check_permission(check_permission)
		return doc

	def record_pdf(self, html, *, options):
		self.pdf = html
		return b"%PDF-attachment"

	@staticmethod
	def throw(message, exc=ValidationError):
		raise exc(message)

	def test_production_order_defaults_respect_source_permissions(self):
		defaults = self.api.get_order_defaults(self.order.name)
		self.assertEqual(defaults, {
			"production_order": "SO-10", "style_no": "STYLE-1", "customer": "Exporter <A>",
			"export_po": "PO-52", "planned_cartons": 0, "planned_pieces": 121,
		})
		self.order.denied.add("read")
		with self.assertRaises(PermissionError):
			self.api.get_order_defaults(self.order.name)

	def test_carton_dimensions_manual_volume_and_suggested_fleet(self):
		groups = [
			{"label": "标准箱", "cartons": 100, "length_cm": "60", "width_cm": "40", "height_cm": "30"},
			{"label": "配比箱", "cartons": 5, "length_cm": "40.50", "width_cm": "40", "height_cm": "30"},
			{"label": "尾箱", "cartons": 7, "manual_cbm": "5.557"},
		]
		result = self.api.preview_packing(json.dumps([groups]))
		self.assertEqual((result["total_cbm"], result["suggested_count"], result["suggestion"]),
						 ("13.000000", 1, "1 × 2.5 吨"))
		self.doc.lines[0].packing_groups_json = json.dumps(groups)
		self.api.sign_dispatch(self.doc.name, self.signature, expected_revision=0)
		self.assertEqual(self.doc.lines[0].planned_cartons, 112)
		self.assertEqual(self.doc.truck_count, 2)
		self.api.download_voucher(self.doc.name, 0)
		self.assertIn("13.000000 m³", self.pdf)

	def test_truck_suggestion_at_capacity_and_mixed_fleet_thresholds(self):
		for cbm, count, suggestion in [
			("13.000001", 1, "1 × 5 吨"), ("26.5", 1, "1 × 5 吨"),
			("26.500001", 1, "1 × 10 吨"), ("53", 1, "1 × 10 吨"),
			("53.000001", 2, "1 × 10 吨 + 1 × 2.5 吨"),
			("79.5", 2, "1 × 10 吨 + 1 × 5 吨"), ("106", 2, "2 × 10 吨"),
		]:
			with self.subTest(cbm=cbm):
				result = self.api.preview_packing([[{"cartons": 1, "manual_cbm": cbm}]])
				self.assertEqual((result["suggested_count"], result["suggestion"]), (count, suggestion))

	def test_partial_and_invalid_packing_are_not_recommended(self):
		manual = {"cartons": 5, "manual_cbm": "15.25"}
		result = self.api.preview_packing([[manual], []])
		self.assertEqual((result["missing_lines"], result["suggested_count"]), (1, 0))
		with self.assertRaises(ValidationError):
			self.api.preview_packing([[{**manual, "length_cm": "60", "width_cm": "40", "height_cm": "30"}]])
		with self.assertRaises(ValidationError):
			self.api.preview_packing([[{"cartons": 2, "length_cm": "60", "width_cm": "40"}]])
		self.roles = ["Export Warehouse"]
		with self.assertRaises(PermissionError):
			self.api.preview_packing([[manual]])

	def test_save_draft_normalizes_order_and_rejects_forged_warehouse_data(self):
		self.doc.lines[0].export_po = "OVERRIDE-PO"
		self.doc.validate()
		row = self.doc.lines[0]
		self.assertEqual((row.style_no, row.customer, row.export_po, row.planned_pieces), (
			"STYLE-1", "Exporter <A>", "OVERRIDE-PO", 115,
		))
		row.actual_pieces = 99
		with self.assertRaises(PermissionError):
			self.doc.validate()
		row.actual_pieces = 0
		self.doc.status = "Shipped"
		with self.assertRaises(PermissionError):
			self.doc.validate()

	def test_sign_and_revise_is_idempotent_and_preserves_voucher_history(self):
		initial = self.api.sign_dispatch(self.doc.name, self.signature, expected_revision=0)
		self.assertEqual(initial["voucher_number"], self.doc.name)
		self.assertEqual(self.api.sign_dispatch(self.doc.name, self.signature, expected_revision=0), initial)
		revised_signature = make_signature(100)
		revised = self.api.sign_dispatch(self.doc.name, revised_signature, truck_count=4, expected_revision=0)
		self.assertEqual(revised["voucher_number"], self.doc.name + "-1")
		self.assertEqual(
			self.api.sign_dispatch(self.doc.name, revised_signature, truck_count=4, expected_revision=0), revised
		)
		self.assertEqual(self.doc.saved, 2)
		self.assertEqual(len(self.doc.revisions), 2)
		self.assertTrue(any(doctype == self.api.DOCTYPE and locked for doctype, _, locked in self.loads))
		self.api.download_voucher(self.doc.name, 0)
		self.assertEqual(self.frappe.local.response.filename, self.doc.name + ".pdf")
		self.assertIn(">2</strong>", self.pdf)
		self.assertIn("Exporter &lt;A&gt;", self.pdf)
		self.assertIn(self.signature, self.pdf)
		self.api.download_voucher(self.doc.name)
		self.assertEqual(self.frappe.local.response.filename, self.doc.name + "-1.pdf")
		self.assertIn(">4</strong>", self.pdf)
		self.assertIn(revised_signature, self.pdf)
		with self.assertRaises(TimestampMismatchError):
			self.api.sign_dispatch(self.doc.name, make_signature(200), truck_count=6, expected_revision=0)
		second_revision = self.api.sign_dispatch(
			self.doc.name, make_signature(200), truck_count=6, expected_revision=1
		)
		self.assertEqual(second_revision["voucher_number"], self.doc.name + "-2")
		self.api.download_voucher(self.doc.name, 1)
		self.assertIn(">4</strong>", self.pdf)

	def test_stale_draft_and_unsigned_input_do_not_create_voucher(self):
		with self.assertRaises(TimestampMismatchError):
			self.api.sign_dispatch(
				self.doc.name, self.signature, expected_revision=0, expected_modified="2026-11-27 08:29:59"
			)
		with self.assertRaises(ValidationError):
			self.api.sign_dispatch(self.doc.name, "https://invalid.test/s.png", expected_revision=0)
		data = bytearray(base64.b64decode(self.signature.split(",", 1)[1]))
		data[29] ^= 1  # Damaged IHDR checksum with an otherwise intact file header.
		corrupt = "data:image/png;base64," + base64.b64encode(data).decode("ascii")
		with self.assertRaises(ValidationError):
			self.api.sign_dispatch(self.doc.name, corrupt, expected_revision=0)
		self.assertEqual(self.doc.revisions, [])

	def test_warehouse_and_finance_are_separate_and_persist_actuals(self):
		self.api.sign_dispatch(self.doc.name, self.signature, expected_revision=0)
		values = [{"name": "row-1", "actual_cartons": 9, "actual_pieces": 113}]
		with self.assertRaises(PermissionError):
			self.api.record_shipment(self.doc.name, "2026-11-27", values)
		self.roles = ["Export Warehouse"]
		with self.assertRaises(ValidationError):
			self.api.record_shipment(self.doc.name, "2026-11-27", [
				{"name": "outside", "actual_cartons": 9, "actual_pieces": 113}
			])
		shipped = self.api.record_shipment(self.doc.name, "2026-11-27", json.dumps(values))
		self.assertEqual(shipped["status"], "Shipped")
		self.assertEqual(self.doc.lines[0].actual_pieces, 113)
		self.assertEqual(self.doc.lines[0].planned_pieces, 115)
		self.assertEqual(self.api.record_shipment(self.doc.name, "2026-11-27", values), shipped)
		with self.assertRaises(PermissionError):
			self.api.record_freight(self.doc.name, freight_paid_on="2026-11-27")
		self.roles = ["Export Finance"]
		self.api.record_freight(self.doc.name, freight_paid_on="2026-11-27")
		self.api.record_freight(self.doc.name, invoice_number="F-123", invoice_received_on="2026-11-27")
		self.assertEqual((self.doc.invoice_number, self.doc.freight_paid_on), ("F-123", date(2026, 11, 27)))
		with self.assertRaises(PermissionError):
			self.doc.validate()
		self.roles = ["Shipping Manager"]
		with self.assertRaises(ValidationError):
			self.api.sign_dispatch(self.doc.name, make_signature(190), truck_count=3, expected_revision=0)
		with self.assertRaises(PermissionError):
			self.doc.on_trash()

	def test_stale_warehouse_and_finance_actions_do_not_overwrite_newer_state(self):
		self.api.sign_dispatch(self.doc.name, self.signature, expected_revision=0)
		self.api.sign_dispatch(self.doc.name, make_signature(200), truck_count=3, expected_revision=0)
		values = [{"name": "row-1", "actual_cartons": 9, "actual_pieces": 113}]
		self.roles = ["Export Warehouse"]
		with self.assertRaises(TimestampMismatchError):
			self.api.record_shipment(self.doc.name, "2026-11-27", values, expected_revision=0)
		self.assertEqual(self.doc.status, "Dispatched")
		self.api.record_shipment(self.doc.name, "2026-11-27", values, expected_revision=1)
		self.roles = ["Export Finance"]
		with self.assertRaises(TimestampMismatchError):
			self.api.record_freight(
				self.doc.name, freight_paid_on="2026-11-27", expected_modified="2026-11-27 08:29:59"
			)
		self.assertFalse(self.doc.freight_paid_on)
		self.api.record_freight(
			self.doc.name, freight_paid_on="2026-11-27", expected_modified=str(self.doc.modified)
		)
		self.assertEqual(str(self.doc.freight_paid_on), "2026-11-27")

	def test_ordinary_save_cannot_replace_signed_history(self):
		self.api.sign_dispatch(self.doc.name, self.signature, expected_revision=0)
		self.doc.before = types.SimpleNamespace(status="Dispatched")
		self.doc.status = "Draft"
		self.doc.flags.export_dispatch_transition = True
		with self.assertRaises(PermissionError):
			self.doc.validate()

	def test_record_freight_partial_update_and_explicit_clear(self):
		self.api.sign_dispatch(self.doc.name, self.signature, expected_revision=0)
		self.roles = ["Export Warehouse"]
		self.api.record_shipment(
			self.doc.name, "2026-11-27", [{"name": "row-1", "actual_cartons": 9, "actual_pieces": 113}]
		)
		self.roles = ["Export Finance"]
		with self.assertRaises(ValidationError):
			self.api.record_freight(self.doc.name, invoice_number="", invoice_received_on="", freight_paid_on="")

		self.api.record_freight(
			self.doc.name, invoice_number="F-100", invoice_received_on="2026-11-26", freight_paid_on="2026-11-27"
		)
		# Omitted (None) fields preserve existing values during partial update.
		self.api.record_freight(self.doc.name, freight_paid_on="2026-11-27")
		self.assertEqual(
			(self.doc.invoice_number, self.doc.invoice_received_on, self.doc.freight_paid_on),
			("F-100", date(2026, 11, 26), date(2026, 11, 27)),
		)
		# Only one of invoice number/date cannot remain set.
		with self.assertRaises(ValidationError):
			self.api.record_freight(self.doc.name, invoice_number="")
		# Explicit empty strings clear invoice fields while keeping payment date.
		self.api.record_freight(self.doc.name, invoice_number="", invoice_received_on="")
		self.assertEqual(
			(self.doc.invoice_number, self.doc.invoice_received_on, self.doc.freight_paid_on),
			(None, None, date(2026, 11, 27)),
		)
		# Finance can explicitly clear all previously saved freight fields.
		self.api.record_freight(self.doc.name, invoice_number="", invoice_received_on="", freight_paid_on="")
		self.assertEqual(
			(self.doc.invoice_number, self.doc.invoice_received_on, self.doc.freight_paid_on),
			(None, None, None),
		)


if __name__ == "__main__":
	unittest.main()
