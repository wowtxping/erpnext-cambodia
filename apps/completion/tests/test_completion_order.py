import base64
import datetime
import importlib.util
import pathlib
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
CONTROLLER_PATH = (
	APP_ROOT / "completion" / "completion" / "doctype" / "completion_order" / "completion_order.py"
)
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

	def __getattr__(self, _name):
		return None

	def set(self, key, val):
		setattr(self, key, val)

	def append(self, key, val):
		lst = getattr(self, key, None)
		if lst is None:
			lst = []
			setattr(self, key, lst)
		lst.append(_FakeDocument(**val) if isinstance(val, dict) else val)

	def as_dict(self):
		return {
			k: v
			for k, v in self.__dict__.items()
			if k not in ("flags", "_prev_doc")
		}

	def get_doc_before_save(self):
		return getattr(self, "_prev_doc", None)

	def check_permission(self, _ptype):
		return None

	def save(self):
		self.validate()


def _load_controller(site_dir: pathlib.Path):
	frappe = types.ModuleType("frappe")
	frappe._ = lambda msg: msg
	frappe._dict = _FakeDict
	frappe.PermissionError = PermissionError
	frappe.ValidationError = ValueError

	def throw(msg, exc=ValueError):
		raise exc(msg)

	frappe.throw = throw
	frappe.whitelist = lambda *a, **kw: (lambda fn: fn)
	frappe.session = types.SimpleNamespace(user="test@example.invalid")
	frappe.get_roles = lambda *_a, **_kw: ["Completion Knitting Supervisor"]
	frappe.has_permission = Mock(return_value=True)
	frappe.get_all = Mock(return_value=[])
	frappe.get_doc = Mock()
	frappe.get_site_path = lambda *parts: str(site_dir.joinpath(*parts))
	frappe.db = types.SimpleNamespace(get_value=Mock(return_value=None))

	utils = types.ModuleType("frappe.utils")
	utils.today = lambda: "2026-12-01"
	utils.now_datetime = lambda: datetime.datetime(2026, 12, 1, 10, 0, 0)
	utils.get_fullname = lambda user: user
	utils.escape_html = lambda s: s
	frappe.utils = utils

	model = types.ModuleType("frappe.model")
	model_doc = types.ModuleType("frappe.model.document")
	model_doc.Document = _FakeDocument

	with patch.dict(
		sys.modules,
		{
			"frappe": frappe,
			"frappe.utils": utils,
			"frappe.model": model,
			"frappe.model.document": model_doc,
		},
	):
		spec = importlib.util.spec_from_file_location("completion_order_under_test", CONTROLLER_PATH)
		mod = importlib.util.module_from_spec(spec)
		spec.loader.exec_module(mod)
	return mod, frappe


class TestCompletionOrderController(unittest.TestCase):
	def setUp(self):
		self._tmp = tempfile.TemporaryDirectory()
		self.addCleanup(self._tmp.cleanup)
		self.site_dir = pathlib.Path(self._tmp.name)
		(self.site_dir / "public" / "files").mkdir(parents=True)
		(self.site_dir / "private" / "files").mkdir(parents=True)
		self.mod, self.frappe = _load_controller(self.site_dir)

	def test_file_url_to_data_uri_blocks_unsafe_data_and_unauthorized_private_files(self):
		self.assertEqual(self.mod._file_url_to_data_uri("data:text/html,<script>alert(1)</script>"), "")
		self.assertEqual(self.mod._file_url_to_data_uri("data:image/svg+xml;base64,PHN2Zz4="), "")

		valid_png = "data:image/PNG;base64,aGVsbG8="
		self.assertEqual(self.mod._file_url_to_data_uri(valid_png), valid_png)

		secret_path = self.site_dir / "private" / "files" / "secret.jpg"
		secret_path.write_bytes(b"SECRET")

		with patch.object(self.mod, "frappe", self.frappe):
			self.frappe.get_all = Mock(return_value=[])
			self.assertEqual(self.mod._file_url_to_data_uri("/private/files/secret.jpg"), "")

			file_doc = types.SimpleNamespace(has_permission=Mock(return_value=False))
			self.frappe.get_all = Mock(return_value=[{"name": "FILE-0001"}])
			self.frappe.get_doc = Mock(return_value=file_doc)
			self.assertEqual(self.mod._file_url_to_data_uri("/private/files/secret.jpg?v=1"), "")
			self.frappe.get_all.assert_called_with(
				"File", filters={"file_url": "/private/files/secret.jpg"}, fields=["name"], limit=1
			)

			file_doc.has_permission = Mock(return_value=True)
			expected = "data:image/jpeg;base64," + base64.b64encode(b"SECRET").decode("ascii")
			self.assertEqual(self.mod._file_url_to_data_uri("/private/files/secret.jpg"), expected)

			txt_path = self.site_dir / "public" / "files" / "note.txt"
			txt_path.write_text("plain", encoding="utf-8")
			self.assertEqual(self.mod._file_url_to_data_uri("/files/note.txt"), "")

	def test_recalculate_skips_unstarted_and_empty_draft_but_keeps_zero_for_done_or_returned(self):
		order = self.mod.CompletionOrder(
			order_qty=1000,
			approved_on=None,
			manager_signature="",
			stages=[
				_FakeDocument(
					department="织机",
					department_order=1,
					stage_status="已完工",
					is_skipped=0,
					work_group="A",
					completion_date="2026-12-01",
					completed_qty=0,
					variance_reason="0件",
				),
				_FakeDocument(
					department="查片",
					department_order=2,
					stage_status="已退回",
					is_skipped=0,
					work_group="A",
					completion_date="2026-12-01",
					completed_qty=0,
					variance_reason="退回重填",
				),
				_FakeDocument(
					department="缝挑",
					department_order=3,
					stage_status="草稿",
					is_skipped=0,
					work_group="A",
					completion_date="2026-12-01",
					completed_qty=0,
					variance_reason="",
					variance_status="少产",
				),
				_FakeDocument(
					department="洗水",
					department_order=4,
					stage_status="未完工",
					is_skipped=0,
					work_group="A",
					completion_date="2026-12-01",
					completed_qty=0,
					variance_reason="",
				),
				_FakeDocument(
					department="车唛",
					department_order=5,
					stage_status="待前序",
					is_skipped=0,
					work_group="A",
					completion_date=None,
					completed_qty=0,
					variance_reason="",
				),
			],
		)
		order._recalculate_rows_and_summary()

		done_row, returned_row, draft_row, pending_row, wait_row = order.stages
		self.assertEqual(done_row.order_variance, -1000)
		self.assertEqual(done_row.variance_status, "少产")
		self.assertEqual(returned_row.order_variance, -1000)
		self.assertEqual(returned_row.variance_status, "少产")

		for blank_row in (draft_row, pending_row, wait_row):
			self.assertIsNone(blank_row.order_variance)
			self.assertEqual(blank_row.variance_status, "")
			self.assertEqual(blank_row.has_prev_dept, 0)
			self.assertEqual(blank_row.prev_department, "")
			self.assertIsNone(blank_row.prev_completed_qty)
			self.assertIsNone(blank_row.prev_variance)

	def test_guard_direct_save_normalizes_dates_and_empty_values(self):
		from completion.domain.workflow import DEPARTMENTS

		prev_stages = [
			_FakeDocument(
				name=f"row-{i}",
				department=dept,
				department_order=i + 1,
				stage_status="草稿" if i == 0 else "待前序",
				supervisor_signature="",
				signed_by="",
				signed_by_name="",
				signed_on=None,
				order_variance=None,
				variance_status="",
				prev_department="",
				prev_completed_qty=None,
				has_prev_dept=0,
				prev_variance=None,
				is_skipped=0,
				skip_reason="",
				work_group="A",
				completion_date=datetime.date(2026, 12, 1) if i == 0 else None,
				completed_qty=None,
				shipped_qty=None,
				stock_qty=None,
				variance_reason="",
			)
			for i, dept in enumerate(DEPARTMENTS)
		]
		curr_stages = [
			_FakeDocument(
				name=f"row-{i}",
				department=dept,
				department_order=i + 1,
				stage_status="草稿" if i == 0 else "待前序",
				supervisor_signature=None,
				signed_by="",
				signed_by_name=None,
				signed_on="",
				order_variance="",
				variance_status="",
				prev_department="",
				prev_completed_qty=None,
				has_prev_dept=0,
				prev_variance=None,
				is_skipped=0,
				skip_reason="",
				work_group="A",
				completion_date="2026-12-01" if i == 0 else "",
				completed_qty="",
				shipped_qty=None,
				stock_qty=None,
				variance_reason="",
			)
			for i, dept in enumerate(DEPARTMENTS)
		]
		prev_doc = self.mod.CompletionOrder(
			current_department="织机",
			stages=prev_stages,
			manager_signature="",
			approved_by="",
			approved_by_name="",
			approved_on=None,
			return_reason="",
			returned_department="",
			returned_by="",
			returned_on=None,
		)
		curr_doc = self.mod.CompletionOrder(
			current_department="织机",
			stages=curr_stages,
			remarks="Updated remarks",
			manager_signature=None,
			approved_by="",
			approved_by_name="",
			approved_on="",
			return_reason="",
			returned_department="",
			returned_by="",
			returned_on="",
		)
		# Viewer with no department edit rights can still update remarks when stage dates match as str vs date.
		curr_doc._guard_direct_save(prev_doc, ["Completion Viewer"], is_admin=False)

	def test_get_production_order_defaults_exposes_can_open_completion_and_locks_on_transitions(self):
		with patch.object(self.mod, "frappe", self.frappe):
			self.frappe.db.get_value = Mock(
				side_effect=[
					{
						"name": "PO-1",
						"factory": "F1",
						"customer": "C1",
						"style_no": "S1",
						"styling": "Pullover",
						"gauge": "12G",
						"process": "织到落",
						"qty": 500,
						"delivery_date": datetime.date(2026, 12, 20),
					},
					"CO-2026-00001",
				]
			)
			self.frappe.has_permission = Mock(side_effect=[True, False])
			res = self.mod.get_production_order_defaults("PO-1")
			self.assertFalse(res["can_open_completion"])

			co_doc = self.mod.CompletionOrder(
				name="CO-2026-00001",
				production_order="PO-1",
				overall_status="进行中",
				current_department="织机",
				order_qty=500,
				approved_on=None,
				manager_signature="",
				stages=[
					_FakeDocument(
						department="织机",
						department_order=1,
						stage_status="草稿",
						is_skipped=0,
						work_group="A",
						completion_date="2026-12-01",
						completed_qty=None,
						shipped_qty=None,
						stock_qty=None,
						variance_reason="",
					)
				],
			)
			co_doc.validate = lambda: co_doc._recalculate_rows_and_summary()
			self.frappe.get_doc = Mock(return_value=co_doc)
			self.mod.save_stage_draft("CO-2026-00001", "织机", completed_qty=0)
			self.frappe.get_doc.assert_called_with("Completion Order", "CO-2026-00001", for_update=True)
			self.assertEqual(co_doc.stages[0].order_variance, -500)


if __name__ == "__main__":
	unittest.main()
