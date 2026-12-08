"""纱线接收单「多款共用」+ 客户搜索 (v1.3.61)."""

import json
import pathlib
import runpy
import sys
import types
import unittest
from unittest.mock import patch

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))

from yarn_management.domain.workflow import yarn_record_belongs_to  # noqa: E402

DOCTYPE_ROOT = APP_ROOT / "yarn_management" / "yarn_management" / "doctype"
RECEIPT_JS = DOCTYPE_ROOT / "yarn_receipt" / "yarn_receipt.js"


class ValidationError(Exception):
	pass


class Doc(types.SimpleNamespace):
	def set(self, key, value):
		setattr(self, key, value)

	def get(self, key, default=None):
		return getattr(self, key, default)


def _fields(name):
	d = json.loads((DOCTYPE_ROOT / name / f"{name}.json").read_text(encoding="utf-8"))
	return d, {f["fieldname"]: f for f in d["fields"]}


def _load_receipt_module():
	mock_frappe = types.SimpleNamespace(
		_=str,
		PermissionError=PermissionError,
		throw=lambda msg, err=ValidationError: (_ for _ in ()).throw(err(msg)),
		whitelist=lambda: (lambda fn: fn),
	)
	snap = {
		"production_order": "PO-1",
		"style_no": "ST-1",
		"customer": "CUST-A",
		"factory": "F1",
		"order_qty": 1200,
		"route_process": "织机",
		"delivery_date": "2026-12-30",
	}
	with patch.dict(sys.modules, {
		"frappe": mock_frappe,
		"frappe.model": types.ModuleType("frappe.model"),
		"frappe.model.document": types.SimpleNamespace(Document=Doc),
		"yarn_management.yarn_management.utils": types.SimpleNamespace(
			compute_composition_standards_from_db=lambda *a, **kw: {},
			fetch_po_snapshot=lambda po: dict(snap),
			get_active_fiber_standards_map=lambda: {},
		),
	}):
		return runpy.run_path(str(DOCTYPE_ROOT / "yarn_receipt" / "yarn_receipt.py"))


class TestReceiptSchema(unittest.TestCase):
	def test_customer_is_first_editable_search(self):
		d, f = _fields("yarn_receipt")
		data_fields = [n for n in d["field_order"] if f[n]["fieldtype"] not in ("Section Break", "Column Break")]
		self.assertEqual(data_fields[0], "customer")
		self.assertEqual(f["customer"]["fieldtype"], "Link")
		self.assertEqual(f["customer"]["options"], "Customer")
		self.assertFalse(f["customer"].get("read_only"))
		self.assertNotIn("fetch_from", f["customer"])

	def test_shared_checkbox_swaps_po_link_for_text(self):
		d, f = _fields("yarn_receipt")
		order = d["field_order"]
		self.assertEqual(f["is_shared"]["fieldtype"], "Check")
		self.assertEqual(f["is_shared"]["label"], "多款共用")
		self.assertEqual(f["shared_styles"]["fieldtype"], "Data")
		# PO link and free text sit in the same slot, checkbox in the column beside them.
		po_i = order.index("production_order")
		self.assertEqual(order[po_i:po_i + 4], ["production_order", "shared_styles", "col_break_po", "is_shared"])
		self.assertNotIn("reqd", f["production_order"])
		self.assertEqual(f["production_order"]["depends_on"], "eval:!doc.is_shared")
		self.assertEqual(f["production_order"]["mandatory_depends_on"], "eval:!doc.is_shared")
		self.assertEqual(f["shared_styles"]["depends_on"], "eval:doc.is_shared")
		self.assertEqual(f["shared_styles"]["mandatory_depends_on"], "eval:doc.is_shared")

	def test_yarn_record_carries_shared_flag(self):
		d, f = _fields("yarn_record")
		self.assertNotIn("reqd", f["production_order"])
		self.assertEqual(f["production_order"]["mandatory_depends_on"], "eval:!doc.is_shared")
		self.assertTrue(f["is_shared"]["read_only"])
		self.assertTrue(f["shared_styles"]["read_only"])

	def test_js_filters_po_by_customer(self):
		js = RECEIPT_JS.read_text(encoding="utf-8")
		self.assertIn('set_query("production_order"', js)
		self.assertIn("filters: { customer: frm.doc.customer }", js)


class TestLotDialog(unittest.TestCase):
	"""v1.3.63 缸号明细 is entered through an 添加缸号 dialog instead of inline inputs."""

	def test_rows_are_entered_by_dialog_not_inline_inputs(self):
		js = RECEIPT_JS.read_text(encoding="utf-8")
		self.assertIn("function openLotDialog(frm, idx, preset, nylon)", js)
		self.assertIn("new frappe.ui.Dialog(", js)
		self.assertIn('id="yarn-lot-add">+ 添加缸号<', js)
		self.assertNotIn("data-lot-idx", js)  # old inline inputs are gone
		for f in ("color_name", "color_code", "dye_lot", "doc_bags", "doc_weight_kg", "received_bags", "received_weight_kg", "remarks"):
			self.assertIn('fieldname: "' + f + '"', js)
		self.assertIn("保存，再加一个缸号", js)

	def test_add_button_prefills_previous_row_color(self):
		js = RECEIPT_JS.read_text(encoding="utf-8")
		self.assertIn("const last = (frm.doc.items || []).filter((r) => isNylon(r) === nylon).slice(-1)[0];", js)
		self.assertIn("openLotDialog(frm, null, preset, nylon)", js)

	def test_nylon_section(self):
		js = RECEIPT_JS.read_text(encoding="utf-8")
		self.assertIn("3. 添加尼龙", js)
		self.assertIn('id="yarn-nylon-add">+ 添加尼龙<', js)
		self.assertIn("NYLON_COMP_SUMMARY = \"100% 锦纶\"", js)
		d, f = _fields("yarn_receipt_item")
		self.assertEqual(f["is_nylon"]["fieldtype"], "Check")
		self.assertEqual(d["field_order"][0], "is_nylon")

	def test_nylon_composition_is_a_known_fiber(self):
		from yarn_management.domain.constants import DEFAULT_FIBER_STANDARDS, NYLON_COMPOSITION_JSON, NYLON_FIBER_NAME
		self.assertIn(NYLON_FIBER_NAME, {x["fiber_name"] for x in DEFAULT_FIBER_STANDARDS})
		self.assertEqual(json.loads(NYLON_COMPOSITION_JSON), [{"fiber": NYLON_FIBER_NAME, "percentage": 100}])
		js = RECEIPT_JS.read_text(encoding="utf-8")
		self.assertIn("NYLON_COMP_JSON = '" + NYLON_COMPOSITION_JSON + "'", js)


class TestReceiptStyleSource(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		cls.mod = _load_receipt_module()

	def _doc(self, **kw):
		base = dict(is_shared=0, shared_styles="", production_order="", customer="", style_no="", factory="",
			order_qty=0, route_process="", delivery_date=None)
		base.update(kw)
		doc = Doc(**base)
		doc._apply_style_source = types.MethodType(self.mod["YarnReceipt"]._apply_style_source, doc)
		return doc

	def test_normal_copies_po_snapshot_and_clears_shared_text(self):
		doc = self._doc(production_order="PO-1", shared_styles="stale")
		doc._apply_style_source()
		self.assertEqual((doc.style_no, doc.customer, doc.order_qty), ("ST-1", "CUST-A", 1200))
		self.assertEqual(doc.shared_styles, "")

	def test_normal_without_po_is_rejected(self):
		with self.assertRaises(ValidationError):
			self._doc()._apply_style_source()

	def test_shared_uses_free_text_and_drops_po(self):
		doc = self._doc(is_shared=1, shared_styles="  ST-1 /  ST-2 ", customer="CUST-B", production_order="PO-1",
			order_qty=1200, route_process="织机", delivery_date="2026-12-30")
		doc._apply_style_source()
		self.assertIsNone(doc.production_order)
		self.assertEqual(doc.shared_styles, "ST-1 / ST-2")
		self.assertEqual(doc.style_no, "ST-1 / ST-2")
		self.assertEqual(doc.customer, "CUST-B")
		self.assertIsNone(doc.order_qty)
		self.assertIsNone(doc.delivery_date)

	def test_shared_needs_styles_and_customer(self):
		with self.assertRaises(ValidationError):
			self._doc(is_shared=1, shared_styles="  ", customer="CUST-B")._apply_style_source()
		with self.assertRaises(ValidationError):
			self._doc(is_shared=1, shared_styles="ST-1/ST-2")._apply_style_source()

	def test_record_snapshot_for_shared_receipt(self):
		doc = self._doc(is_shared=1, shared_styles="ST-1/ST-2", customer="CUST-B", factory="F2")
		snap = self.mod["receipt_style_snapshot"](doc)
		self.assertEqual(snap["is_shared"], 1)
		self.assertIsNone(snap["production_order"])
		self.assertEqual((snap["style_no"], snap["shared_styles"], snap["customer"]), ("ST-1/ST-2", "ST-1/ST-2", "CUST-B"))

	def test_record_snapshot_for_normal_receipt(self):
		snap = self.mod["receipt_style_snapshot"](self._doc(production_order="PO-1"))
		self.assertEqual((snap["production_order"], snap["is_shared"], snap["style_no"]), ("PO-1", 0, "ST-1"))


class TestSharedRecordsOnIssueReturn(unittest.TestCase):
	def test_own_po_record(self):
		self.assertTrue(yarn_record_belongs_to({"production_order": "PO-1"}, "PO-1", "CUST-A"))

	def test_other_po_record_rejected(self):
		self.assertFalse(yarn_record_belongs_to({"production_order": "PO-2", "customer": "CUST-A"}, "PO-1", "CUST-A"))

	def test_shared_record_same_customer(self):
		rec = {"production_order": None, "is_shared": 1, "customer": "CUST-A"}
		self.assertTrue(yarn_record_belongs_to(rec, "PO-1", "CUST-A"))
		self.assertFalse(yarn_record_belongs_to(rec, "PO-1", "CUST-B"))
		self.assertFalse(yarn_record_belongs_to(rec, "PO-1", ""))


if __name__ == "__main__":
	unittest.main()
