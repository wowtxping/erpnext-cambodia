import pathlib
import runpy
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))

from yarn_management.domain.aql import compute_yarn_aql_plan  # noqa: E402
from yarn_management.domain.constants import (  # noqa: E402
	ISSUE_DRAFT,
	ISSUE_SIGNED,
	ISSUE_WAIT_SIGN,
	QC_FAIL,
	QC_PASS,
	QC_WAIT_QA,
	RETURN_DONE,
	RETURN_DRAFT,
	RETURN_WAIT_SIGN,
)
from yarn_management.domain.standards import (  # noqa: E402
	compute_blend_standards,
	default_fiber_standards_map,
	evaluate_moisture,
	evaluate_yarn_count,
)
from yarn_management.domain.workflow import detect_multi_dye_lots  # noqa: E402


class ValidationError(Exception):
	pass


class MockFlags(dict):
	def __getattr__(self, key):
		return self.get(key)

	def __setattr__(self, key, value):
		self[key] = value


class BaseMockDoc(types.SimpleNamespace):
	def check_permission(self, action):
		pass

	def set(self, key, value):
		setattr(self, key, value)

	def get(self, key, default=None):
		return getattr(self, key, default)

	def as_dict(self):
		return dict(self.__dict__)


class TestYarnSecurityAndFixes(unittest.TestCase):
	def test_file_url_to_data_uri_blocks_unsafe_data_and_unauthorized_private_files(self):
		with tempfile.TemporaryDirectory() as tmp:
			priv_dir = pathlib.Path(tmp) / "private" / "files"
			pub_dir = pathlib.Path(tmp) / "public" / "files"
			priv_dir.mkdir(parents=True)
			pub_dir.mkdir(parents=True)
			(priv_dir / "secret.jpg").write_bytes(b"\xff\xd8\xff\xe0secret")
			(priv_dir / "allowed.png").write_bytes(b"\x89PNG\r\n\x1a\nallowed")
			(pub_dir / "notes.txt").write_text("plain text", encoding="utf-8")

			files_db = {
				"/private/files/secret.jpg": ("FILE-SECRET", False),
				"/private/files/allowed.png": ("FILE-ALLOWED", True),
			}

			def get_all(doctype, filters=None, **kwargs):
				if doctype == "File":
					url = (filters or {}).get("file_url")
					if url in files_db:
						return [{"name": files_db[url][0]}]
				return []

			def get_doc(doctype, name=None, **kwargs):
				for _url, (doc_name, permitted) in files_db.items():
					if doc_name == name:
						return types.SimpleNamespace(has_permission=lambda perm: permitted)
				raise KeyError(name)

			mock_frappe = types.SimpleNamespace(
				_=str,
				get_site_path=lambda *parts: str(pathlib.Path(tmp).joinpath(*parts)),
				get_all=get_all,
				get_doc=get_doc,
				db=types.SimpleNamespace(exists=lambda *a, **kw: False),
			)

			with patch.dict(sys.modules, {"frappe": mock_frappe}):
				mod = runpy.run_path(str(APP_ROOT / "yarn_management" / "yarn_management" / "utils.py"))
				fn = mod["file_url_to_data_uri"]

				# Unsafe data URIs blocked
				self.assertEqual(fn("data:text/html,<script>alert(1)</script>"), "")
				self.assertEqual(fn("data:image/svg+xml;base64,PHN2Zz4="), "")
				# Valid data URI (case-insensitive subtype) allowed
				valid_data = "data:image/PNG;base64,iVBORw0KGgo="
				self.assertEqual(fn(valid_data), valid_data)

				# Unauthorized or missing private files blocked
				self.assertEqual(fn("/private/files/secret.jpg"), "")
				self.assertEqual(fn("/private/files/secret.jpg?v=1"), "")
				self.assertEqual(fn("/private/files/missing.jpg"), "")

				# Authorized private image allowed
				out = fn("/private/files/allowed.png?t=1")
				self.assertTrue(out.startswith("data:image/png;base64,"))

				# Non-image public file blocked
				self.assertEqual(fn("/files/notes.txt"), "")

	def test_zero_tolerances_and_sample_bags_bounds(self):
		self.assertEqual(evaluate_yarn_count(26.0, 26.0, 0.0)["result"], "PASS")
		self.assertEqual(evaluate_yarn_count(26.0, 26.1, 0.0)["result"], "FAIL")
		self.assertEqual(evaluate_moisture(13.04, 13.04, 15.0, 0.0)["result"], "PASS")
		self.assertEqual(evaluate_moisture(13.10, 13.04, 15.0, 0.0)["result"], "FAIL")

		std_map = default_fiber_standards_map()
		std_map["棉"]["regain_tolerance_pct"] = 0.0
		std_map["棉"]["count_tolerance_pct"] = 0.0
		blend = compute_blend_standards([{"fiber": "棉", "percentage": 100}], std_map)
		self.assertEqual(blend["regain_tolerance_pct"], 0.0)
		self.assertEqual(blend["count_tolerance_pct"], 0.0)

		with self.assertRaises(ValueError):
			compute_yarn_aql_plan(50, 1000.0, sample_bags=51)
		# Weight-only lot (lot_bags == 0) allows sample_bags > 0
		plan = compute_yarn_aql_plan(0, 1000.0, sample_bags=10)
		self.assertEqual(plan["sample_bags"], 10)

	def test_detect_multi_dye_lots_casefold(self):
		multi = detect_multi_dye_lots([
			{"production_order": "PO-1", "color_name": "Navy", "dye_lot": "L1", "is_closed": 0},
			{"production_order": "PO-1", "color_name": "navy", "dye_lot": "L2", "is_closed": 0},
			{"production_order": "PO-1", "color_name": "Black", "dye_lot": "B1", "is_closed": 0},
			{"production_order": "PO-1", "color_name": "black", "dye_lot": "b1", "is_closed": 0},
		])
		self.assertIn(("PO-1", "Navy"), multi)
		self.assertIn(("PO-1", "navy"), multi)
		self.assertNotIn(("PO-1", "Black"), multi)

	def test_yarn_record_blocks_direct_system_field_mutation(self):
		mock_frappe = types.SimpleNamespace(
			_=str,
			PermissionError=PermissionError,
			session=types.SimpleNamespace(user="user@example.com"),
			get_roles=lambda: ["Yarn Warehouse Supervisor"],
			throw=lambda msg, err=ValidationError: (_ for _ in ()).throw(err(msg)),
			whitelist=lambda: (lambda fn: fn),
			db=types.SimpleNamespace(get_value=lambda *a, **kw: None, exists=lambda *a, **kw: False),
		)
		with patch.dict(sys.modules, {
			"frappe": mock_frappe,
			"frappe.model": types.ModuleType("frappe.model"),
			"frappe.model.document": types.SimpleNamespace(Document=BaseMockDoc),
			"yarn_management.yarn_management.utils": types.SimpleNamespace(
				compute_composition_standards_from_db=lambda *a, **kw: {},
				fetch_po_snapshot=lambda po: {},
			),
		}):
			mod = runpy.run_path(
				str(APP_ROOT / "yarn_management" / "yarn_management" / "doctype" / "yarn_record" / "yarn_record.py")
			)
			YarnRecord = mod["YarnRecord"]

			prev = BaseMockDoc(
				qc_status="合格",
				is_stocked=1,
				shelf_location="Y-A-01-01",
				received_weight_kg=100.0,
				received_bags=4,
				issued_weight_kg=0.0,
				issued_bags=0,
				returned_weight_kg=0.0,
				returned_bags=0,
				current_stock_weight_kg=100.0,
				current_stock_bags=4,
				lifecycle_status="在库",
				is_closed=0,
			)
			doc = YarnRecord(
				**prev.__dict__,
				production_order="",
				composition_json="",
				doc_bags=4,
				doc_weight_kg=100.0,
				shade_card_status="无需制卡",
				flags=MockFlags(allow_system_sync=False),
				is_new=lambda: False,
				get_doc_before_save=lambda: prev,
			)
			# Mutating a protected field without allow_system_sync fails
			doc.current_stock_weight_kg = 500.0
			with self.assertRaises(PermissionError):
				doc.validate()

			# Allowed when allow_system_sync=True
			doc.flags.allow_system_sync = True
			doc.validate()

	def test_yarn_issue_guards_duplicates_wait_sign_and_direct_sign_jump(self):
		locks_acquired = []

		def get_doc(doctype, name=None, for_update=False, **kwargs):
			if for_update:
				locks_acquired.append((doctype, name))
			if doctype == "Yarn Issue":
				return issue_doc
			return yarn_rec

		mock_frappe = types.SimpleNamespace(
			_=str,
			PermissionError=PermissionError,
			get_roles=lambda: ["Yarn Warehouse Supervisor", "Yarn Workshop User"],
			session=types.SimpleNamespace(user="sup@example.com"),
			utils=types.SimpleNamespace(get_fullname=lambda u: u, now_datetime=lambda: "2026-12-01"),
			has_permission=lambda *a, **kw: True,
			throw=lambda msg, err=ValidationError: (_ for _ in ()).throw(err(msg)),
			whitelist=lambda: (lambda fn: fn),
			get_doc=get_doc,
			db=types.SimpleNamespace(get_value=lambda *a, **kw: None),
		)
		with patch.dict(sys.modules, {
			"frappe": mock_frappe,
			"frappe.model": types.ModuleType("frappe.model"),
			"frappe.model.document": types.SimpleNamespace(Document=BaseMockDoc),
			"yarn_management.yarn_management.utils": types.SimpleNamespace(fetch_po_snapshot=lambda po: {}, get_shared_yarn_records=lambda *a, **kw: []),
		}):
			mod = runpy.run_path(
				str(APP_ROOT / "yarn_management" / "yarn_management" / "doctype" / "yarn_issue" / "yarn_issue.py")
			)
			YarnIssue = mod["YarnIssue"]

			# Duplicate yarn_record rejected
			dup = YarnIssue(
				production_order="",
				work_group="A",
				issue_status=ISSUE_DRAFT,
				items=[types.SimpleNamespace(yarn_record="YR-1"), types.SimpleNamespace(yarn_record="YR-1")],
				flags=MockFlags(),
				is_new=lambda: True,
				get_doc_before_save=lambda: None,
			)
			with self.assertRaises(ValidationError):
				dup.validate()

			# Direct status jump to 已签收 blocked
			jump = YarnIssue(
				production_order="",
				work_group="A",
				issue_status=ISSUE_SIGNED,
				items=[],
				flags=MockFlags(),
				is_new=lambda: True,
				get_doc_before_save=lambda: None,
			)
			with self.assertRaises(PermissionError):
				jump.validate()

			# ISSUE_WAIT_SIGN frozen against direct modification
			wait_prev = BaseMockDoc(issue_status=ISSUE_WAIT_SIGN)
			wait_edit = YarnIssue(
				production_order="",
				work_group="A",
				issue_status=ISSUE_WAIT_SIGN,
				items=[],
				flags=MockFlags(),
				is_new=lambda: False,
				get_doc_before_save=lambda: wait_prev,
			)
			with self.assertRaises(PermissionError):
				wait_edit.validate()

			# sign_receive_yarn_issue locks issue + sorted Yarn Record and sets allow_system_sync
			yarn_rec = BaseMockDoc(
				name="YR-1",
				composition_summary="100% Cotton",
				dye_lot="L1",
				is_stocked=1,
				qc_status=QC_PASS,
				is_closed=0,
				current_stock_weight_kg=50.0,
				current_stock_bags=2,
				issued_weight_kg=0.0,
				issued_bags=0,
				flags=MockFlags(),
				save=lambda **kw: None,
			)
			issue_doc = YarnIssue(
				name="YIS-1",
				issue_status=ISSUE_WAIT_SIGN,
				receiver_name="",
				items=[types.SimpleNamespace(yarn_record="YR-1", issue_weight_kg=10.0, issue_bags=1)],
				flags=MockFlags(),
				save=lambda **kw: None,
			)
			mod["sign_receive_yarn_issue"]("YIS-1", "/files/sig.jpg", "Receiver")
			self.assertIn(("Yarn Issue", "YIS-1"), locks_acquired)
			self.assertIn(("Yarn Record", "YR-1"), locks_acquired)
			self.assertTrue(yarn_rec.flags.allow_system_sync)
			self.assertEqual(issue_doc.issue_status, ISSUE_SIGNED)

	def test_yarn_return_validates_shelf_and_guards_status(self):
		shelf_checks = []
		mock_frappe = types.SimpleNamespace(
			_=str,
			PermissionError=PermissionError,
			get_roles=lambda: ["Yarn Warehouse Supervisor"],
			session=types.SimpleNamespace(user="sup@example.com"),
			utils=types.SimpleNamespace(get_fullname=lambda u: u, now_datetime=lambda: "2026-12-01"),
			has_permission=lambda *a, **kw: True,
			throw=lambda msg, err=ValidationError: (_ for _ in ()).throw(err(msg)),
			whitelist=lambda: (lambda fn: fn),
			db=types.SimpleNamespace(get_value=lambda *a, **kw: None),
		)
		mock_yarn_record_mod = types.SimpleNamespace(
			_validate_shelf_location=lambda loc: (shelf_checks.append(loc) or loc)
		)
		yarn_rec = BaseMockDoc(
			name="YR-1",
			composition_summary="100% Cotton",
			dye_lot="L1",
			is_closed=0,
			issued_weight_kg=20.0,
			issued_bags=1,
			returned_weight_kg=0.0,
			returned_bags=0,
			flags=MockFlags(),
			save=lambda **kw: None,
		)
		return_doc = BaseMockDoc(
			name="YRT-1",
			return_status=RETURN_WAIT_SIGN,
			close_yarns=1,
			items=[types.SimpleNamespace(yarn_record="YR-1", return_weight_kg=5.0, return_bags=0, shelf_location="Y-A-01-01")],
			flags=MockFlags(),
			save=lambda **kw: None,
		)
		mock_frappe.get_doc = lambda dt, name=None, **kw: return_doc if dt == "Yarn Return" else yarn_rec

		with patch.dict(sys.modules, {
			"frappe": mock_frappe,
			"frappe.model": types.ModuleType("frappe.model"),
			"frappe.model.document": types.SimpleNamespace(Document=BaseMockDoc),
			"yarn_management.yarn_management.doctype.yarn_record.yarn_record": mock_yarn_record_mod,
			"yarn_management.yarn_management.utils": types.SimpleNamespace(fetch_po_snapshot=lambda po: {}, get_shared_yarn_records=lambda *a, **kw: []),
		}):
			mod = runpy.run_path(
				str(APP_ROOT / "yarn_management" / "yarn_management" / "doctype" / "yarn_return" / "yarn_return.py")
			)
			YarnReturn = mod["YarnReturn"]

			# Direct jump to 已完成 blocked
			jump = YarnReturn(
				production_order="",
				work_group="A",
				return_status=RETURN_DONE,
				items=[],
				flags=MockFlags(),
				is_new=lambda: True,
				get_doc_before_save=lambda: None,
			)
			with self.assertRaises(PermissionError):
				jump.validate()

			# confirm_yarn_return validates shelf_location and sets allow_system_sync
			mod["confirm_yarn_return"]("YRT-1", "/files/sig.jpg", "Supervisor")
			self.assertEqual(shelf_checks, ["Y-A-01-01"])
			self.assertTrue(yarn_rec.flags.allow_system_sync)
			self.assertEqual(return_doc.return_status, RETURN_DONE)

	def test_qa_review_refuses_closed_or_issued_record_fail(self):
		qc_doc = BaseMockDoc(
			name="YQI-1",
			yarn_record="YR-ISSUED",
			inspection_status=QC_WAIT_QA,
			flags=MockFlags(),
			save=lambda **kw: None,
		)
		mock_frappe = types.SimpleNamespace(
			_=str,
			PermissionError=PermissionError,
			get_roles=lambda: ["Yarn QA"],
			session=types.SimpleNamespace(user="qa@example.com"),
			utils=types.SimpleNamespace(get_fullname=lambda u: u, now_datetime=lambda: "2026-12-01", today=lambda: "2026-12-01"),
			has_permission=lambda *a, **kw: True,
			throw=lambda msg, err=ValidationError: (_ for _ in ()).throw(err(msg)),
			whitelist=lambda: (lambda fn: fn),
			get_doc=lambda *a, **kw: qc_doc,
			db=types.SimpleNamespace(
				get_value=lambda dt, name, fields=None, as_dict=False, **kw: {
					"is_closed": 0,
					"issued_weight_kg": 10.0,
					"issued_bags": 1,
				},
				exists=lambda *a, **kw: True,
			),
		)
		with patch.dict(sys.modules, {
			"frappe": mock_frappe,
			"frappe.model": types.ModuleType("frappe.model"),
			"frappe.model.document": types.SimpleNamespace(Document=BaseMockDoc),
			"yarn_management.yarn_management.utils": types.SimpleNamespace(compute_composition_standards_from_db=lambda *a, **kw: {}),
		}):
			mod = runpy.run_path(
				str(APP_ROOT / "yarn_management" / "yarn_management" / "doctype" / "yarn_quality_inspection" / "yarn_quality_inspection.py")
			)
			with self.assertRaises(ValidationError):
				mod["qa_review_yarn_inspection"]("YQI-1", "不合格", "/files/qa.jpg")


if __name__ == "__main__":
	unittest.main()
