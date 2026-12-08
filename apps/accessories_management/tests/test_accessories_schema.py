import json
import pathlib
import re
import sys
import unittest

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))

from accessories_management.domain.constants import (  # noqa: E402
	ALL_ACCESSORY_ROLES,
	DEFAULT_ACCESSORY_DEFECTS,
	DEFAULT_ACCESSORY_TYPES,
	DEFAULT_SHELF_COLUMNS,
	DEFAULT_SHELF_LOCATIONS,
	HOME_CARDS,
	WORK_GROUP_ROWS,
)

DOCTYPE_ROOT = APP_ROOT / "accessories_management" / "accessories_management" / "doctype"
ROLE_JSON = APP_ROOT / "accessories_management" / "fixtures" / "role.json"
PRINT_HTML = (
	APP_ROOT
	/ "accessories_management"
	/ "accessories_management"
	/ "print_format"
	/ "accessory_trim_card_a4"
	/ "accessory_trim_card_a4.html"
)
COMMON_JS = APP_ROOT / "accessories_management" / "public" / "js" / "accessories_common.js"
HOME_JS = APP_ROOT / "accessories_management" / "public" / "js" / "accessories_home.js"

FORBIDDEN_META_FIELDNAMES = {"process", "fields", "permissions", "status"}


class TestAccessoriesSchema(unittest.TestCase):
	def test_all_doctype_json_valid_and_safe(self):
		json_files = sorted(DOCTYPE_ROOT.glob("*/*.json"))
		self.assertGreaterEqual(len(json_files), 12)
		for jf in json_files:
			data = json.loads(jf.read_text(encoding="utf-8"))
			self.assertEqual(data["module"], "Accessories Management", msg=f"Bad module in {jf}")
			fieldnames = {f["fieldname"] for f in data.get("fields", [])}
			overlap = fieldnames & FORBIDDEN_META_FIELDNAMES
			self.assertFalse(overlap, msg=f"Meta-colliding fieldnames {overlap} in {jf}")

		trim_json = json.loads((DOCTYPE_ROOT / "accessory_trim_card" / "accessory_trim_card.json").read_text(encoding="utf-8"))
		po_field = next(f for f in trim_json["fields"] if f["fieldname"] == "production_order")
		self.assertEqual(po_field.get("unique"), 1)

	def test_roles_and_seeds_consistent(self):
		roles = json.loads(ROLE_JSON.read_text(encoding="utf-8"))
		self.assertEqual({r["role_name"] for r in roles}, set(ALL_ACCESSORY_ROLES))
		self.assertEqual(len(DEFAULT_ACCESSORY_TYPES), 26)
		type_names = {t["type_name"] for t in DEFAULT_ACCESSORY_TYPES}
		for required in ("产地唛", "旗仔唛", "特殊唛", "PO唛", "挂牌贴纸", "胶袋贴纸", "挂绳", "枪针", "干燥剂", "铁牌"):
			self.assertIn(required, type_names)
		iron_plate = next(t for t in DEFAULT_ACCESSORY_TYPES if t["type_name"] == "铁牌")
		self.assertEqual(iron_plate["category"], "五金与辅料")
		self.assertEqual(len({t["type_code"] for t in DEFAULT_ACCESSORY_TYPES}), len(DEFAULT_ACCESSORY_TYPES))
		po_label = next(t for t in DEFAULT_ACCESSORY_TYPES if t["type_name"] == "PO唛")
		self.assertEqual(po_label["category"], "唛类")
		self.assertEqual(po_label["type_code"], "LBL-PO")
		self.assertGreaterEqual(len(DEFAULT_ACCESSORY_DEFECTS), 10)
		self.assertGreaterEqual(len(DEFAULT_SHELF_LOCATIONS), 16)

		common_text = COMMON_JS.read_text(encoding="utf-8")
		for row in WORK_GROUP_ROWS:
			for g in row:
				self.assertIn(f'"{g}"', common_text)

		print_text = PRINT_HTML.read_text(encoding="utf-8")
		self.assertIn("@page", print_text)
		self.assertIn("A4 portrait", print_text)

	def test_trilingual_home_and_defective_schema(self):
		home_text = HOME_JS.read_text(encoding="utf-8")
		self.assertEqual(len(HOME_CARDS), 10)
		self.assertIn("size_rules", {c["id"] for c in HOME_CARDS})
		for card in HOME_CARDS:
			self.assertIn(card["zh"], home_text)
			self.assertIn(card["en"], home_text)
			self.assertIn(card["km"], home_text)

		for d in DEFAULT_ACCESSORY_DEFECTS:
			self.assertTrue((d.get("defect_name_km") or "").strip(), msg=f"Missing defect_name_km in {d['defect_code']}")

		defect_json = json.loads((DOCTYPE_ROOT / "accessory_defect" / "accessory_defect.json").read_text(encoding="utf-8"))
		self.assertIn("defect_name_km", {f["fieldname"] for f in defect_json["fields"]})

		style_status_json = json.loads(
			(DOCTYPE_ROOT / "accessory_style_status" / "accessory_style_status.json").read_text(encoding="utf-8")
		)
		self.assertIn("manual_arrived_complete", {f["fieldname"] for f in style_status_json["fields"]})
		style_status_fields = {f["fieldname"]: f for f in style_status_json["fields"]}
		self.assertEqual(style_status_fields["pp_line_arrived"]["fieldtype"], "Check")
		for fn in ("pp_line_marked_by", "pp_line_marked_by_name", "pp_line_marked_on"):
			self.assertIn(fn, style_status_json["field_order"])

		size_run_json = json.loads(
			(DOCTYPE_ROOT / "accessory_size_run" / "accessory_size_run.json").read_text(encoding="utf-8")
		)
		sr_perm = {p["role"]: p for p in size_run_json["permissions"]}
		self.assertEqual(sr_perm["Accessories QC"].get("create"), 1)
		self.assertEqual(sr_perm["Accessories QC"].get("write"), 1)
		self.assertEqual(sr_perm["Accessories QA"].get("create"), 1)
		self.assertEqual(sr_perm["Accessories QA"].get("write"), 1)

		def_json = json.loads(
			(DOCTYPE_ROOT / "accessory_defective_record" / "accessory_defective_record.json").read_text(encoding="utf-8")
		)
		perm_by_role = {p["role"]: p for p in def_json["permissions"]}
		self.assertEqual(perm_by_role["Accessories QC"].get("create"), 1)
		self.assertEqual(perm_by_role["Accessories QC"].get("write"), 1)
		loc_field = next(f for f in def_json["fields"] if f["fieldname"] == "storage_location")
		self.assertEqual(loc_field.get("default"), "不合格辅料柜")
		self.assertEqual(loc_field.get("read_only"), 1)

		rec_item_json = json.loads(
			(DOCTYPE_ROOT / "accessory_receipt_item" / "accessory_receipt_item.json").read_text(encoding="utf-8")
		)
		rec_item_fields = {f["fieldname"] for f in rec_item_json["fields"]}
		self.assertIn("use_category_breakdown", rec_item_fields)
		self.assertIn("category_breakdown_json", rec_item_fields)

		rec_json = json.loads(
			(DOCTYPE_ROOT / "accessory_record" / "accessory_record.json").read_text(encoding="utf-8")
		)
		self.assertIn("category_breakdown_json", {f["fieldname"] for f in rec_json["fields"]})

		form_js = (APP_ROOT / "accessories_management" / "accessories_management" / "doctype" / "accessory_receipt" / "accessory_receipt.js").read_text(encoding="utf-8")
		dt_js = (DOCTYPE_ROOT / "accessory_receipt" / "accessory_receipt.js").read_text(encoding="utf-8")
		self.assertEqual(form_js, dt_js)
		for token in ("data-cat-toggle-idx", "data-cat-add-idx", "data-cat-del-idx", 'data-cat-field="po"', ">PO</th>", "分类明细"):
			self.assertIn(token, form_js)

	def test_factory_shelf_layout_and_receipt_size_run_default(self):
		self.assertEqual(len(DEFAULT_SHELF_LOCATIONS), 204)
		expected_cols = [
			("A", 1, 30),
			("B", 31, 60),
			("C", 61, 96),
			("D", 97, 132),
			("E", 133, 168),
			("F", 169, 204),
		]
		self.assertEqual(list(DEFAULT_SHELF_COLUMNS), expected_cols)
		for col_idx, (letter, start, end) in enumerate(expected_cols, start=1):
			col_rows = [r for r in DEFAULT_SHELF_LOCATIONS if r["zone"] == letter]
			self.assertEqual([r["location_code"] for r in col_rows], [f"{letter}-{n}" for n in range(start, end + 1)])
			self.assertEqual([r["row_index"] for r in col_rows], list(range(start, end + 1)))
			self.assertTrue(all(r["col_index"] == col_idx for r in col_rows))

		shelf_json = json.loads(
			(DOCTYPE_ROOT / "accessory_shelf_location" / "accessory_shelf_location.json").read_text(encoding="utf-8")
		)
		self.assertEqual(shelf_json["sort_field"], "row_index")
		self.assertEqual(shelf_json["sort_order"], "ASC")

		form_js = (APP_ROOT / "accessories_management" / "accessories_management" / "doctype" / "accessory_receipt" / "accessory_receipt.js").read_text(
			encoding="utf-8"
		)
		dt_js = (DOCTYPE_ROOT / "accessory_receipt" / "accessory_receipt.js").read_text(encoding="utf-8")
		self.assertEqual(form_js, dt_js)
		self.assertNotIn('frappe.db.get_value("Accessory Size Run"', form_js)
		self.assertIn("awesomplete-selectcomplete", form_js)

		common_text = COMMON_JS.read_text(encoding="utf-8")
		dash_text = (
			APP_ROOT
			/ "accessories_management"
			/ "accessories_management"
			/ "page"
			/ "accessories_dashboard"
			/ "accessories_dashboard.js"
		).read_text(encoding="utf-8")
		self.assertIn("groupShelfColumns", common_text)
		self.assertIn("acc-shelf-racks", common_text)
		self.assertIn("groupShelfColumns", dash_text)
		self.assertIn("acc-shelf-racks", dash_text)

	def test_photo_compression_and_shared_camera_delegation(self):
		common_text = COMMON_JS.read_text(encoding="utf-8")
		self.assertIn("100 * 1024", common_text)
		self.assertIn("compressImageToMaxBytes", common_text)
		self.assertIn("window.ErpPhotoCompress.compressFile", common_text)
		self.assertIn("window.ErpCamera.uploadFile", common_text)
		self.assertIn("window.ErpCamera.open", common_text)
		shared = (COMMON_JS.parent / "photo_compress.js").read_text(encoding="utf-8")
		self.assertIn("createImageBitmap", shared)
		shared_cam = (COMMON_JS.parent / "photo_camera.js").read_text(encoding="utf-8")
		self.assertIn("XMLHttpRequest", shared_cam)
		self.assertIn("erp-cam-album", shared_cam)

		trim_js = (DOCTYPE_ROOT / "accessory_trim_card" / "accessory_trim_card.js").read_text(encoding="utf-8")
		self.assertIn("window.ErpCamera.open", trim_js)

		def_js = (
			APP_ROOT
			/ "accessories_management"
			/ "accessories_management"
			/ "page"
			/ "accessories_defective"
			/ "accessories_defective.js"
		).read_text(encoding="utf-8")
		self.assertIn("window.ErpCamera.open", def_js)

		hooks_text = (APP_ROOT / "accessories_management" / "hooks.py").read_text(encoding="utf-8")
		self.assertIn("accessories_common.js?v=14", hooks_text)
		self.assertIn("photo_camera.js", hooks_text)

	def test_no_brand_name_leak(self):
		self_path = pathlib.Path(__file__).resolve()
		for path in APP_ROOT.rglob("*"):
			if not path.is_file() or path.resolve() == self_path:
				continue
			if "__pycache__" in path.parts or ".git" in path.parts:
				continue
			if path.suffix in {".py", ".js", ".json", ".html", ".toml", ".md", ".txt"}:
				content = path.read_text(encoding="utf-8").lower()
				self.assertNotIn("knitwear_", content, msg=f"Brand leak in {path}")

if __name__ == "__main__":
	unittest.main()


class TestPpLineStatus(unittest.TestCase):
	"""PP线 is a status only (arrived / not arrived), independent of accessory arrival."""

	API_PY = APP_ROOT / "accessories_management" / "api.py"
	RECORDS_JS = APP_ROOT / "accessories_management" / "accessories_management" / "page" / "accessories_records" / "accessories_records.js"

	def test_api_sets_pp_line_without_quantity_or_arrival_gate(self):
		src = self.API_PY.read_text(encoding="utf-8")
		m = re.search(r"def set_style_pp_line_arrived\((.*?)\)\s*->\s*dict:(.*?)\n@frappe\.whitelist", src, re.S)
		self.assertIsNotNone(m)
		params, body = m.group(1), m.group(2)
		self.assertNotIn("qty", params)
		self.assertNotIn("is_arrived_complete", body)
		self.assertNotIn("evaluate_style_arrival_completeness", body)
		self.assertIn('"pp_line_arrived": bool(', src)
		self.assertIn('"pp_line": {', src)

	def test_records_page_shows_pp_badge_and_button(self):
		js = self.RECORDS_JS.read_text(encoding="utf-8")
		self.assertIn("PP线 ✔", js)
		self.assertIn("PP线 ×", js)
		self.assertIn("添加PP线", js)
		self.assertIn("accessories_management.api.set_style_pp_line_arrived", js)
		# list card: PP badge sits in the bottom-right corner, not in the top-right status column
		self.assertIn("'<div class=\"acc-rec-pp-corner\">' + ppLineBadgeHtml(s.pp_line_arrived)", js)
		self.assertNotIn("arrivalBadgeHtml(s.is_arrived_complete, s.arrival_label) +\n\t\t\t\t\tppLineBadgeHtml(", js)
		# detail header keeps it right under the 已来齐 pill
		self.assertEqual(js.count("arrivalBadgeHtml(arr.is_arrived_complete, arr.arrival_label) +\n\t\t\tppLineBadgeHtml("), 1)


class TestHomeDashboardBadge(unittest.TestCase):
	"""主页辅料看板卡片显示在库款号数，而不是在库记录条数。"""

	def test_dashboard_card_counts_in_stock_styles(self):
		card = next(c for c in HOME_CARDS if c["id"] == "dashboard")
		self.assertEqual(card["badge_key"], "in_stock_style_count")
		self.assertEqual(card["badge_prefix"], "在库款号")
		home_js = HOME_JS.read_text(encoding="utf-8")
		self.assertIn('badge_key: "in_stock_style_count"', home_js)
		self.assertIn('badge_prefix: "在库款号"', home_js)
		api_src = (APP_ROOT / "accessories_management" / "api.py").read_text(encoding="utf-8")
		self.assertIn('"in_stock_style_count": int(', api_src)
		self.assertIn('group_by="production_order"', api_src)
