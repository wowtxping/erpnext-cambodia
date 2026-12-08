from __future__ import annotations

import pathlib
import sys
import types
import unittest
from unittest import mock

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))

with mock.patch.dict(sys.modules, {"frappe": types.ModuleType("frappe")}):
	from accessories_management import install as install_mod  # noqa: E402
	from accessories_management.patches.v1_0 import (  # noqa: E402
		backfill_default_type_policies as patch_mod,
		enable_optional_size_split_for_labels as optional_split_patch_mod,
		enable_shared_for_labels as shared_patch_mod,
		sync_factory_shelf_locations as shelf_patch_mod,
	)


class TestAccessoriesPatch(unittest.TestCase):
	def _make_fake_frappe(self):
		fake_frappe = types.ModuleType("frappe")
		fake_frappe.db = mock.Mock()
		fake_frappe.get_doc = mock.Mock()
		return fake_frappe

	def test_should_backfill_policy_cases(self):
		self.assertTrue(patch_mod.should_backfill_policy("", 0))
		self.assertTrue(patch_mod.should_backfill_policy(None, 0))
		self.assertTrue(patch_mod.should_backfill_policy("不分码", 0))
		self.assertFalse(patch_mod.should_backfill_policy("必须分码", 0))
		self.assertFalse(patch_mod.should_backfill_policy("可选分码", 0))
		self.assertFalse(patch_mod.should_backfill_policy("不分码", 1))

	def test_execute_backfills_all_four_untouched_rows(self):
		fake_frappe = self._make_fake_frappe()
		rows_by_code = {
			"LBL-SIZE": {"name": "尺码唛", "size_split_policy": "不分码", "is_shared": 0},
			"LBL-CARE": {"name": "洗水唛", "size_split_policy": "不分码", "is_shared": 0},
			"LBL-PO": {"name": "PO唛", "size_split_policy": "不分码", "is_shared": 0},
			"TAG-HANG": {"name": "吊牌", "size_split_policy": "不分码", "is_shared": 0},
			"TAG-BAR": {"name": "条码贴纸", "size_split_policy": "不分码", "is_shared": 0},
			"TAG-HSTK": {"name": "挂牌贴纸", "size_split_policy": "不分码", "is_shared": 0},
			"TAG-PSTK": {"name": "胶袋贴纸", "size_split_policy": "不分码", "is_shared": 0},
			"TRM-CORD": {"name": "绳带", "size_split_policy": "不分码", "is_shared": 0},
		}
		fake_frappe.db.exists.return_value = True
		fake_frappe.db.get_value.side_effect = lambda dt, filters, fields, as_dict=False: rows_by_code.get(
			filters["type_code"]
		)

		with mock.patch.object(patch_mod, "frappe", fake_frappe):
			patch_mod.execute()

		calls = {
			call.args[1]: (call.args[2], call.kwargs.get("update_modified"))
			for call in fake_frappe.db.set_value.call_args_list
		}
		self.assertEqual(
			calls,
			{
				"尺码唛": ({"size_split_policy": "必须分码", "is_shared": 0}, False),
				"洗水唛": ({"size_split_policy": "可选分码", "is_shared": 0}, False),
				"PO唛": ({"size_split_policy": "可选分码", "is_shared": 0}, False),
				"吊牌": ({"size_split_policy": "可选分码", "is_shared": 1}, False),
				"条码贴纸": ({"size_split_policy": "可选分码", "is_shared": 0}, False),
				"挂牌贴纸": ({"size_split_policy": "可选分码", "is_shared": 0}, False),
				"胶袋贴纸": ({"size_split_policy": "可选分码", "is_shared": 0}, False),
				"绳带": ({"size_split_policy": "不分码", "is_shared": 1}, False),
			},
		)

	def test_execute_skips_customized_and_missing_rows_and_missing_doctype(self):
		fake_frappe = self._make_fake_frappe()
		fake_frappe.db.exists.return_value = False
		with mock.patch.object(patch_mod, "frappe", fake_frappe):
			patch_mod.execute()
		fake_frappe.db.get_value.assert_not_called()
		fake_frappe.db.set_value.assert_not_called()

		fake_frappe = self._make_fake_frappe()
		rows_by_code = {
			"LBL-SIZE": {"name": "尺码唛", "size_split_policy": "可选分码", "is_shared": 0},
			"LBL-CARE": {"name": "洗水唛", "size_split_policy": "必须分码", "is_shared": 0},
			"TAG-HANG": {"name": "吊牌", "size_split_policy": "不分码", "is_shared": 1},
			"TRM-CORD": None,
		}
		fake_frappe.db.exists.return_value = True
		fake_frappe.db.get_value.side_effect = lambda dt, filters, fields, as_dict=False: rows_by_code.get(
			filters["type_code"]
		)
		with mock.patch.object(patch_mod, "frappe", fake_frappe):
			patch_mod.execute()
		fake_frappe.db.set_value.assert_not_called()

	def test_ensure_seed_accessory_types_includes_default_policies_on_fresh_insert(self):
		fake_frappe = self._make_fake_frappe()
		fake_frappe.db.exists.side_effect = lambda dt, name=None: dt == "DocType"

		with mock.patch.object(install_mod, "frappe", fake_frappe):
			install_mod.ensure_seed_accessory_types()

		inserted_by_code = {
			call.args[0]["type_code"]: call.args[0]
			for call in fake_frappe.get_doc.call_args_list
		}
		self.assertEqual(inserted_by_code["LBL-SIZE"]["size_split_policy"], "必须分码")
		self.assertEqual(inserted_by_code["LBL-SIZE"]["is_shared"], 1)
		self.assertEqual(inserted_by_code["LBL-CARE"]["size_split_policy"], "可选分码")
		self.assertEqual(inserted_by_code["LBL-CARE"]["is_shared"], 0)
		self.assertEqual(inserted_by_code["LBL-PO"]["size_split_policy"], "可选分码")
		self.assertEqual(inserted_by_code["LBL-PO"]["is_shared"], 0)
		self.assertEqual(inserted_by_code["TAG-HANG"]["size_split_policy"], "可选分码")
		self.assertEqual(inserted_by_code["TAG-HANG"]["is_shared"], 1)
		self.assertEqual(inserted_by_code["TAG-BAR"]["size_split_policy"], "可选分码")
		self.assertEqual(inserted_by_code["TAG-BAR"]["is_shared"], 0)
		self.assertEqual(inserted_by_code["TAG-HSTK"]["size_split_policy"], "可选分码")
		self.assertEqual(inserted_by_code["TAG-HSTK"]["is_shared"], 0)
		self.assertEqual(inserted_by_code["TAG-PSTK"]["size_split_policy"], "可选分码")
		self.assertEqual(inserted_by_code["TAG-PSTK"]["is_shared"], 0)
		self.assertEqual(inserted_by_code["TRM-CORD"]["size_split_policy"], "不分码")
		self.assertEqual(inserted_by_code["TRM-CORD"]["is_shared"], 1)
		self.assertEqual(inserted_by_code["LBL-MAIN"]["size_split_policy"], "不分码")
		self.assertEqual(inserted_by_code["LBL-MAIN"]["is_shared"], 1)
		self.assertEqual(inserted_by_code["LBL-ORIG"]["is_shared"], 1)
		self.assertEqual(inserted_by_code["LBL-SPEC"]["is_shared"], 1)
		self.assertEqual(inserted_by_code["TRM-BTN"]["is_shared"], 1)
		self.assertEqual(inserted_by_code["TRM-ZIP"]["is_shared"], 0)
		self.assertEqual(inserted_by_code["LBL-COMP"]["is_shared"], 0)

	def test_enable_shared_for_labels_flips_codes_and_renamed_types(self):
		fake_frappe = self._make_fake_frappe()
		by_code = {"LBL-MAIN": "主唛", "LBL-ORIG": "产地唛", "LBL-SIZE": None, "LBL-SPEC": "特殊唛", "TRM-BTN": "纽扣"}
		existing = {"主唛": 0, "产地唛": 1, "特殊唛": 0, "尺码标": 0, "纽扣": 0}

		def get_value(dt, filters, field, **kwargs):
			if isinstance(filters, dict):
				return by_code.get(filters["type_code"])
			return existing.get(filters)

		fake_frappe.db.exists.side_effect = lambda dt, name=None: dt == "DocType" or name in existing
		fake_frappe.db.get_value.side_effect = get_value

		with mock.patch.object(shared_patch_mod, "frappe", fake_frappe):
			shared_patch_mod.execute()

		updated = sorted(call.args[1] for call in fake_frappe.db.set_value.call_args_list)
		self.assertEqual(updated, sorted(["主唛", "特殊唛", "尺码标", "纽扣"]))
		for call in fake_frappe.db.set_value.call_args_list:
			self.assertEqual(call.args[2:4], ("is_shared", 1))
			self.assertFalse(call.kwargs.get("update_modified"))

	def test_should_enable_optional_size_split_cases(self):
		self.assertTrue(optional_split_patch_mod.should_enable_optional_size_split(""))
		self.assertTrue(optional_split_patch_mod.should_enable_optional_size_split(None))
		self.assertTrue(optional_split_patch_mod.should_enable_optional_size_split("不分码"))
		self.assertFalse(optional_split_patch_mod.should_enable_optional_size_split("必须分码"))
		self.assertFalse(optional_split_patch_mod.should_enable_optional_size_split("可选分码"))

	def test_enable_optional_size_split_upgrades_all_target_types(self):
		fake_frappe = self._make_fake_frappe()
		rows_by_code = {
			"LBL-CARE": {"name": "洗水唛", "size_split_policy": ""},
			"LBL-PO": {"name": "PO唛", "size_split_policy": "不分码"},
			"TAG-HANG": {"name": "吊牌", "size_split_policy": "不分码"},
			"TAG-BAR": {"name": "条码贴纸", "size_split_policy": None},
			"TAG-HSTK": {"name": "挂牌贴纸", "size_split_policy": "不分码"},
			"TAG-PSTK": {"name": "胶袋贴纸", "size_split_policy": "不分码"},
		}
		fake_frappe.db.exists.return_value = True
		fake_frappe.db.get_value.side_effect = lambda dt, filters, fields, as_dict=False: rows_by_code.get(
			filters["type_code"]
		)

		with mock.patch.object(optional_split_patch_mod, "frappe", fake_frappe):
			optional_split_patch_mod.execute()

		calls = {
			call.args[1]: (call.args[2], call.kwargs.get("update_modified"))
			for call in fake_frappe.db.set_value.call_args_list
		}
		self.assertEqual(
			calls,
			{
				"洗水唛": ({"size_split_policy": "可选分码"}, False),
				"PO唛": ({"size_split_policy": "可选分码"}, False),
				"吊牌": ({"size_split_policy": "可选分码"}, False),
				"条码贴纸": ({"size_split_policy": "可选分码"}, False),
				"挂牌贴纸": ({"size_split_policy": "可选分码"}, False),
				"胶袋贴纸": ({"size_split_policy": "可选分码"}, False),
			},
		)

	def test_enable_optional_size_split_skips_configured_and_missing(self):
		fake_frappe = self._make_fake_frappe()
		fake_frappe.db.exists.return_value = False
		with mock.patch.object(optional_split_patch_mod, "frappe", fake_frappe):
			optional_split_patch_mod.execute()
		fake_frappe.db.get_value.assert_not_called()
		fake_frappe.db.set_value.assert_not_called()

		fake_frappe = self._make_fake_frappe()
		rows_by_code = {
			"LBL-CARE": {"name": "洗水唛", "size_split_policy": "可选分码"},
			"LBL-PO": {"name": "PO唛", "size_split_policy": "必须分码"},
			"TAG-HANG": None,
			"TAG-BAR": {"name": "条码贴纸", "size_split_policy": "可选分码"},
			"TAG-HSTK": {"name": "挂牌贴纸", "size_split_policy": "必须分码"},
			"TAG-PSTK": None,
		}
		fake_frappe.db.exists.return_value = True
		fake_frappe.db.get_value.side_effect = lambda dt, filters, fields, as_dict=False: rows_by_code.get(
			filters["type_code"]
		)
		with mock.patch.object(optional_split_patch_mod, "frappe", fake_frappe):
			optional_split_patch_mod.execute()
		fake_frappe.db.set_value.assert_not_called()

	def test_sync_factory_shelf_locations_skips_when_doctype_missing(self):
		fake_frappe = self._make_fake_frappe()
		fake_frappe.delete_doc = mock.Mock()
		fake_frappe.db.exists.return_value = False
		with mock.patch.object(shelf_patch_mod, "frappe", fake_frappe):
			shelf_patch_mod.execute()
		fake_frappe.get_doc.assert_not_called()
		fake_frappe.db.set_value.assert_not_called()
		fake_frappe.delete_doc.assert_not_called()

	def test_sync_factory_shelf_locations_inserts_missing_and_deletes_unreferenced_legacy(self):
		from accessories_management.domain.constants import (
			DEFAULT_DEFECTIVE_CABINET,
			DEFAULT_SHELF_LOCATIONS,
			LEGACY_SAMPLE_SHELF_CODES,
		)

		fake_frappe = self._make_fake_frappe()
		fake_frappe.delete_doc = mock.Mock()
		legacy_set = set(LEGACY_SAMPLE_SHELF_CODES)

		def fake_exists(dt, name=None):
			if dt == "DocType":
				return name in ("Accessory Shelf Location", "Accessory Record", "Accessory Return Item")
			if dt == "Accessory Shelf Location":
				return name in legacy_set
			return False

		fake_frappe.db.exists.side_effect = fake_exists

		with mock.patch.object(shelf_patch_mod, "frappe", fake_frappe):
			shelf_patch_mod.execute()

		inserted_codes = [call.args[0]["location_code"] for call in fake_frappe.get_doc.call_args_list]
		self.assertEqual(len(inserted_codes), 205)
		self.assertEqual(
			set(inserted_codes),
			{item["location_code"] for item in DEFAULT_SHELF_LOCATIONS} | {DEFAULT_DEFECTIVE_CABINET["location_code"]},
		)
		fake_frappe.db.set_value.assert_not_called()
		deleted_codes = [call.args[1] for call in fake_frappe.delete_doc.call_args_list]
		self.assertEqual(set(deleted_codes), legacy_set)

	def test_sync_factory_shelf_locations_updates_existing_and_deactivates_referenced_legacy(self):
		from accessories_management.domain.constants import (
			DEFAULT_DEFECTIVE_CABINET,
			DEFAULT_SHELF_LOCATIONS,
		)

		fake_frappe = self._make_fake_frappe()
		fake_frappe.delete_doc = mock.Mock()
		factory_codes = {item["location_code"] for item in DEFAULT_SHELF_LOCATIONS}
		defective_code = DEFAULT_DEFECTIVE_CABINET["location_code"]
		existing_legacy = {"A-01-01", "B-02-04", "C-01-01"}

		def fake_exists(dt, name=None):
			if dt == "DocType":
				return name in ("Accessory Shelf Location", "Accessory Record", "Accessory Return Item")
			if dt == "Accessory Shelf Location":
				return name in factory_codes or name == defective_code or name in existing_legacy
			if dt == "Accessory Record" and isinstance(name, dict):
				return name.get("shelf_location") == "A-01-01"
			if dt == "Accessory Return Item" and isinstance(name, dict):
				return name.get("shelf_location") == "B-02-04"
			return False

		fake_frappe.db.exists.side_effect = fake_exists

		with mock.patch.object(shelf_patch_mod, "frappe", fake_frappe):
			shelf_patch_mod.execute()

		fake_frappe.get_doc.assert_not_called()
		updated_factory = {
			call.args[1]: call.args[2]
			for call in fake_frappe.db.set_value.call_args_list
			if isinstance(call.args[2], dict)
		}
		self.assertEqual(set(updated_factory.keys()), factory_codes)
		self.assertNotIn(defective_code, updated_factory)

		deactivated = {
			call.args[1]: (call.args[2], call.args[3], call.kwargs.get("update_modified"))
			for call in fake_frappe.db.set_value.call_args_list
			if call.args[2] == "is_active"
		}
		self.assertEqual(
			deactivated,
			{
				"A-01-01": ("is_active", 0, False),
				"B-02-04": ("is_active", 0, False),
			},
		)
		deleted_codes = [call.args[1] for call in fake_frappe.delete_doc.call_args_list]
		self.assertEqual(deleted_codes, ["C-01-01"])


if __name__ == "__main__":
	unittest.main()
