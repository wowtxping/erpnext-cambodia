"""Offline controller and install hook tests for knitwear_piece_rate."""

from __future__ import annotations

import datetime
import importlib.util
import json
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

APP_ROOT = Path(__file__).resolve().parents[1]
PKG_ROOT = APP_ROOT / "knitwear_piece_rate"
DOCTYPE_ROOT = PKG_ROOT / "knitwear_piece_rate" / "doctype"
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))


class _FakeDict(dict):
	__getattr__ = dict.get
	__setattr__ = dict.__setitem__


class _FakeDocument:
	def __init__(self, **kwargs):
		for k, v in kwargs.items():
			setattr(self, k, v)
		if not hasattr(self, "flags") or self.flags is None:
			self.flags = _FakeDict()

	def get(self, key, default=None):
		return getattr(self, key, default)

	def set(self, key, val):
		setattr(self, key, val)

	def append(self, key, val):
		lst = getattr(self, key, None)
		if lst is None:
			lst = []
			setattr(self, key, lst)
		lst.append(_FakeDict(val) if isinstance(val, dict) else val)

	def as_dict(self):
		return {k: v for k, v in self.__dict__.items() if k not in ("flags", "_prev_doc")}

	def get_doc_before_save(self):
		return getattr(self, "_prev_doc", None)

	def is_new(self):
		return bool(getattr(self, "_is_new", False))


def _make_fake_frappe():
	frappe = types.ModuleType("frappe")
	frappe._ = lambda msg: msg
	frappe._dict = _FakeDict
	frappe.PermissionError = PermissionError
	frappe.DuplicateEntryError = RuntimeError
	frappe.QueryDeadlockError = RuntimeError

	def throw(msg, exc=ValueError):
		raise exc(msg)

	frappe.throw = throw
	frappe.whitelist = lambda *a, **kw: (lambda fn: fn)
	frappe.session = types.SimpleNamespace(user="sup@example.invalid")
	frappe.flags = _FakeDict()
	frappe.get_roles = Mock(return_value=["Piece Rate Requester"])
	frappe.has_permission = Mock(return_value=True)
	frappe.get_list = Mock(return_value=[])
	frappe.get_all = Mock(return_value=[])
	frappe.get_doc = Mock()
	frappe.new_doc = Mock(side_effect=lambda dt: _FakeDocument(doctype=dt, save=Mock(), insert=Mock()))
	frappe.clear_cache = Mock()
	frappe.db = types.SimpleNamespace(
		get_value=Mock(return_value=None),
		exists=Mock(return_value=False),
		escape=lambda val: f"'{val}'",
		sql=Mock(return_value=[]),
	)
	frappe.qb = types.SimpleNamespace(
		get_query=Mock(return_value=types.SimpleNamespace(run=Mock(return_value=[])))
	)

	utils = types.ModuleType("frappe.utils")
	utils.today = lambda: "2026-12-01"
	utils.now_datetime = lambda: datetime.datetime(2026, 12, 1, 10, 0, 0)
	utils.flt = lambda val, prec=None: round(float(val or 0), prec) if prec is not None else float(val or 0)
	frappe.utils = utils

	model = types.ModuleType("frappe.model")
	model_doc = types.ModuleType("frappe.model.document")
	model_doc.Document = _FakeDocument
	return frappe, utils, model, model_doc


def _load_module(mod_name: str, path: Path, frappe_tuple):
	frappe, utils, model, model_doc = frappe_tuple
	with patch.dict(
		sys.modules,
		{
			"frappe": frappe,
			"frappe.utils": utils,
			"frappe.model": model,
			"frappe.model.document": model_doc,
		},
	):
		spec = importlib.util.spec_from_file_location(mod_name, path)
		mod = importlib.util.module_from_spec(spec)
		spec.loader.exec_module(mod)
	return mod


class PieceRateControllerTests(unittest.TestCase):
	def setUp(self):
		self.ft = _make_fake_frappe()
		self.frappe = self.ft[0]
		self.approval_mod = _load_module(
			"pra_ctrl_under_test",
			DOCTYPE_ROOT / "style_piece_rate_approval" / "style_piece_rate_approval.py",
			self.ft,
		)
		self.cost_mod = _load_module(
			"ppc_ctrl_under_test",
			DOCTYPE_ROOT / "production_piece_cost" / "production_piece_cost.py",
			self.ft,
		)
		self.install_mod = _load_module(
			"pra_install_under_test",
			PKG_ROOT / "install.py",
			self.ft,
		)

	def test_get_list_filter_options_includes_submitters_today_and_user_names(self):
		with patch.object(self.approval_mod, "frappe", self.frappe):
			self.frappe.get_list = Mock(
				return_value=[
					{
						"stage_process": "缝盘",
						"owner": "a@example.invalid",
						"submitted_by": "b@example.invalid",
						"submitted_on": "2026-12-01 09:00:00",
						"customer": "C1",
						"style_no": "S1",
					},
					{
						"stage_process": "缝盘",
						"owner": "a@example.invalid",
						"submitted_by": "a@example.invalid",
						"submitted_on": "2026-11-30 18:00:00",
						"customer": "C1",
						"style_no": "S1",
					},
					{
						"stage_process": "织机",
						"owner": "c@example.invalid",
						"submitted_by": "",
						"submitted_on": None,
						"customer": "C2",
						"style_no": "S2",
					},
				]
			)
			self.frappe.get_all = Mock(
				return_value=[
					{"name": "a@example.invalid", "full_name": "Alice"},
					{"name": "b@example.invalid", "full_name": "Bob"},
					{"name": "c@example.invalid", "full_name": "Carol"},
				]
			)
			res = self.approval_mod.get_list_filter_options()
			self.assertEqual(res["submitter_today_total"], 1)
			self.assertEqual(
				res["submitters"],
				[
					{"value": "b@example.invalid", "label": "Bob", "today": 1, "n": 1},
					{"value": "a@example.invalid", "label": "Alice", "today": 0, "n": 1},
				],
			)
			self.assertEqual(res["user_names"]["b@example.invalid"], "Bob")

	def test_submitted_validate_does_not_sync_changed_po_fields_and_permissions_optimized(self):
		with patch.object(self.approval_mod, "frappe", self.frappe):
			self.frappe.get_roles = Mock(return_value=["Piece Rate Manager"])
			self.frappe.session.user = "mgr@example.invalid"
			prev = _FakeDocument(
				name="PRA-1",
				production_order="PO-1",
				factory="OLD-FAC",
				customer="OLD-CUST",
				style_no="ST-1",
				stage_process="织机",
				work_mode="A",
				supplier="",
				rate_uom="件",
				currency="USD",
				linking_premium=0,
				unit_price=0.5,
				effective_date="2026-12-01",
				remarks="",
				front_photo="/files/f.jpg",
				back_photo="/files/b.jpg",
				supervisor_signature="data:image/png;base64,SIG",
				workflow_state="已提交",
				docstatus=0,
			)
			curr = self.approval_mod.StylePieceRateApproval(**prev.as_dict())
			curr._prev_doc = prev
			self.frappe.db.get_value = Mock(side_effect=AssertionError("should not query PO on submitted state"))
			curr.validate()

			# has_permission: new doc with REQUESTER_ROLE can read; own/draft skips peer SQL; read on loaded doc skips db.get_value
			self.frappe.get_roles = Mock(return_value=["Piece Rate Requester"])
			self.frappe.session.user = "sup@example.invalid"
			new_doc = _FakeDocument(_is_new=True, stage_process="织机")
			self.assertTrue(self.approval_mod.has_permission(new_doc, "read", "sup@example.invalid"))

			loaded_draft = _FakeDocument(
				name="PRA-2",
				_is_new=False,
				stage_process="织机",
				workflow_state="草稿",
				owner="sup@example.invalid",
				submitted_by="",
				docstatus=0,
				style_no="ST-1",
			)
			self.frappe.db.get_value = Mock(side_effect=AssertionError("should read from loaded doc"))
			self.frappe.db.sql = Mock(side_effect=AssertionError("should skip peer SQL for own/draft"))
			self.assertTrue(self.approval_mod.has_permission(loaded_draft, "read", "sup@example.invalid"))

			# get_permission_query_conditions deduplicates peer_clause when REQUESTER_ROLE + supervisor role both present
			self.frappe.get_roles = Mock(return_value=["Piece Rate Requester", "Piece Rate Knitting Supervisor"])
			cond = self.approval_mod.get_permission_query_conditions("sup@example.invalid")
			self.assertEqual(cond.count("AS `own_pra`"), 1)

	def test_preview_piece_rate_zero_price_returns_validation_and_lock_uses_for_update(self):
		with patch.object(self.cost_mod, "frappe", self.frappe):
			self.frappe.db.get_value = Mock(
				return_value={"factory": "F1", "customer": "C1", "style_no": "ST-1", "qty": 100}
			)
			self.frappe.get_all = Mock(
				return_value=[
					{
						"name": "PRA-1",
						"factory": "F1",
						"customer": "C1",
						"style_no": "ST-1",
						"stage_process": "织机",
						"work_mode": "A",
						"supplier": "",
						"rate_uom": "件",
						"currency": "USD",
						"unit_price": 0,
						"effective_date": "2026-11-01",
						"version_no": 1,
						"workflow_state": "已批准",
						"docstatus": 1,
						"approved_on": "2026-11-01 10:00:00",
						"creation": "2026-11-01 09:00:00",
					}
				]
			)
			res = self.cost_mod.preview_piece_rate("PO-1", "织机", "A", "2026-12-01", planned_qty=10)
			# An unpriced approval is skipped, so the scope has no usable rate.
			self.assertEqual(res["found"], False)
			self.assertEqual(res["reason"], "not_found")
			self.assertIn("缺价", res["message"])

			self.frappe.qb.get_query = Mock(
				return_value=types.SimpleNamespace(run=Mock(return_value=[{"name": "PPC-EXISTING"}]))
			)
			doc = _FakeDocument(
				name="PPC-NEW",
				production_order="PO-1",
				stage_process="织机",
				batch_no="B01",
				work_mode="A",
				pricing_date="2026-12-01",
				planned_qty=10,
			)
			with self.assertRaises(RuntimeError):
				self.cost_mod._lock_rate_snapshot(doc)
			self.assertTrue(self.frappe.qb.get_query.call_args.kwargs["for_update"])

	def test_workspace_install_preserves_extra_shortcuts_and_cards(self):
		existing_ws = _FakeDocument(
			_is_new=False,
			name="缝盘主管",
			label="缝盘主管",
			roles=[_FakeDict(role="Piece Rate Requester")],
			shortcuts=[
				_FakeDict(label="开始验货", type="DocType", link_to="Production Order", doc_view="List", color="Green"),
				_FakeDict(label="计件单价审批", type="DocType", link_to="Style Piece Rate Approval", doc_view="List", color="Orange"),
				_FakeDict(label="生产完工单", type="DocType", link_to="Completion Order", doc_view="List", color="Green"),
			],
			links=[_FakeDict(label="extra-link")],
			charts=[_FakeDict(chart_name="extra-chart")],
			number_cards=[_FakeDict(number_card_name="extra-card")],
			quick_lists=[],
			custom_blocks=[],
			content=json.dumps(
				[
					{"id": "link-sup-piece-rate", "type": "shortcut", "data": {"shortcut_name": "计件单价审批", "col": 6}},
					{"id": "completion-shortcut-缝盘主管", "type": "shortcut", "data": {"shortcut_name": "生产完工单", "col": 6}},
					{"id": "extra-card-block", "type": "number_card", "data": {"number_card_name": "extra-card", "col": 6}},
				],
				ensure_ascii=False,
			),
			save=Mock(),
		)
		with patch.object(self.install_mod, "frappe", self.frappe):
			self.frappe.db.exists = Mock(
				side_effect=lambda dt, name=None: (dt == "Workspace" and name == "缝盘主管") or dt == "Role"
			)
			self.frappe.get_doc = Mock(return_value=existing_ws)
			self.install_mod.ensure_department_supervisor_profile_and_home()

			labels = [s["label"] for s in existing_ws.shortcuts]
			self.assertIn("生产完工单", labels)
			for s in self.install_mod.DEPT_SUPERVISOR_SHORTCUTS:
				self.assertIn(s["label"], labels)
			self.assertEqual(len(existing_ws.number_cards), 1)
			blocks = json.loads(existing_ws.content)
			self.assertTrue(any(b.get("id") == "completion-shortcut-缝盘主管" for b in blocks))
			self.assertTrue(any(b.get("id") == "extra-card-block" for b in blocks))


if __name__ == "__main__":
	unittest.main()
