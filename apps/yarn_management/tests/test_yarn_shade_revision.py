import pathlib
import runpy
import sys
import types
import unittest
from unittest.mock import patch

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))

from yarn_management.domain.constants import SHADE_CONFIRMED, SHADE_DRAFT, SHADE_PENDING, SHADE_WAIT_QA

CONTROLLER = APP_ROOT / "yarn_management" / "yarn_management" / "doctype" / "yarn_shade_lot_card" / "yarn_shade_lot_card.py"


class ValidationError(Exception):
	pass


class ShadeCardDocument(types.SimpleNamespace):
	def check_permission(self, action):
		pass

	def append(self, fieldname, values):
		getattr(self, fieldname).append(types.SimpleNamespace(**values))


class TestYarnShadeRevision(unittest.TestCase):
	def setUp(self):
		self.records = {name: {"name": name, "dye_lot": name} for name in ("L1", "L2")}
		self.old_card = ShadeCardDocument(
			name="CARD-1",
			production_order="PO-1",
			color_name="Navy",
			card_status=SHADE_CONFIRMED,
			qa_signature="signed-old",
			lots=[types.SimpleNamespace(yarn_record=name) for name in self.records],
		)
		self.cards = {self.old_card.name: self.old_card}
		self.hidden_names = set()

		def get_value(doctype, filters, fieldname="name", **kwargs):
			if doctype == "Production Order":
				return filters
			if doctype == "Yarn Record":
				return self.records[filters].get(fieldname)
			return next(reversed(self.cards), None)

		def get_doc(doctype, name=None, **kwargs):
			if isinstance(doctype, str):
				return self.cards[name]
			doc = self.controller["YarnShadeLotCard"](
				name=f"CARD-{len(self.cards) + 1}",
				production_order=doctype["production_order"],
				color_name=doctype["color_name"],
				composition_summary="",
				yarn_count="",
				card_status=SHADE_DRAFT,
				lots=[],
			)
			def insert():
				self.cards[doc.name] = doc
			doc.insert = insert
			return doc

		def throw(message, error=ValidationError):
			raise error(message)

		frappe = types.SimpleNamespace(
			_=str,
			PermissionError=PermissionError,
			db=types.SimpleNamespace(
				get_value=get_value,
				get_values=lambda *args, **kwargs: list(self.records),
				set_value=lambda doctype, name, fields, **kwargs: self.records[name].update(fields),
			),
			qb=types.SimpleNamespace(
				get_query=lambda *args, **kwargs: types.SimpleNamespace(
					run=lambda **options: [row for name, row in self.records.items() if name not in self.hidden_names],
				),
			),
			get_doc=get_doc,
			get_roles=lambda: ["Yarn QA"],
			session=types.SimpleNamespace(user="qa@example.test"),
			utils=types.SimpleNamespace(get_fullname=lambda user: user, now_datetime=lambda: "2026-11-26"),
			has_permission=lambda *args, **kwargs: True,
			throw=throw,
			whitelist=lambda: lambda fn: fn,
		)
		with patch.dict(sys.modules, {
			"frappe": frappe,
			"frappe.model": types.ModuleType("frappe.model"),
			"frappe.model.document": types.SimpleNamespace(Document=ShadeCardDocument),
			"yarn_management.yarn_management.utils": types.SimpleNamespace(
				fetch_po_snapshot=lambda production_order: {},
				file_url_to_data_uri=None,
			),
		}):
			self.controller = runpy.run_path(str(CONTROLLER))

	def test_late_lot_opens_one_separate_draft_and_preserves_signed_card(self):
		open_card = self.controller["get_or_create_shade_card"]
		self.assertEqual(open_card("PO-1", "Navy"), self.old_card.name)

		self.records["L3"] = {"name": "L3", "dye_lot": "L3"}
		new_name = open_card("PO-1", "Navy")
		self.assertNotEqual(new_name, self.old_card.name)
		self.assertEqual(open_card("PO-1", "Navy"), new_name)
		self.assertEqual(len(self.cards), 2)
		self.assertEqual(self.cards[new_name].card_status, SHADE_DRAFT)
		self.assertEqual([row.dye_lot for row in self.cards[new_name].lots], ["L1", "L2", "L3"])
		self.assertEqual(self.records["L3"]["shade_lot_card"], new_name)
		self.assertEqual(self.records["L3"]["shade_card_status"], SHADE_PENDING)
		self.assertEqual(self.old_card.card_status, SHADE_CONFIRMED)
		self.assertEqual(self.old_card.qa_signature, "signed-old")
		self.assertEqual([row.yarn_record for row in self.old_card.lots], ["L1", "L2"])

	def test_pending_card_cannot_be_approved_after_late_lot(self):
		self.old_card.card_status = SHADE_WAIT_QA
		self.records["L3"] = {"name": "L3", "dye_lot": "L3"}
		with self.assertRaises(ValidationError):
			self.controller["qa_confirm_shade_card"](self.old_card.name, "确认", "qa-signature")
		self.assertEqual(self.old_card.card_status, SHADE_WAIT_QA)

	def test_restricted_reviewer_cannot_skip_hidden_lot(self):
		self.old_card.card_status = SHADE_WAIT_QA
		self.records["L3"] = {"name": "L3", "dye_lot": "L3"}
		self.hidden_names.add("L3")
		with self.assertRaises(PermissionError):
			self.controller["qa_confirm_shade_card"](self.old_card.name, "确认", "qa-signature")
		self.assertEqual(self.old_card.card_status, SHADE_WAIT_QA)
		self.assertNotIn("shade_card_status", self.records["L3"])

	def test_qc_signed_card_rejects_direct_edit(self):
		edit = self.controller["YarnShadeLotCard"](
			production_order="PO-1",
			card_status=SHADE_WAIT_QA,
			flags={},
			is_new=lambda: False,
			get_doc_before_save=lambda: types.SimpleNamespace(card_status=SHADE_WAIT_QA),
		)
		with self.assertRaises(PermissionError):
			edit.validate()

	def test_latest_signed_card_can_be_confirmed(self):
		self.old_card.card_status = SHADE_WAIT_QA
		self.old_card.flags = types.SimpleNamespace()
		self.old_card.save = lambda: None
		self.old_card.as_dict = lambda: {"card_status": self.old_card.card_status}
		result = self.controller["qa_confirm_shade_card"](self.old_card.name, "确认", "qa-signature")
		self.assertEqual(result["card_status"], SHADE_CONFIRMED)
		self.assertEqual(self.old_card.qa_signature, "qa-signature")
		self.assertTrue(all(row["shade_card_status"] == SHADE_CONFIRMED for row in self.records.values()))
