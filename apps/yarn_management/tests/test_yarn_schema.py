import json
import pathlib
import re
import sys
import unittest

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))

from yarn_management.domain.constants import (  # noqa: E402
	ALL_YARN_ROLES,
	DEFAULT_FIBER_STANDARDS,
	DEFAULT_YARN_DEFECTS,
	DEFAULT_YARN_SHELF_LOCATIONS,
	HOME_CARDS,
	WORK_GROUP_ROWS,
)

DOCTYPE_ROOT = APP_ROOT / "yarn_management" / "yarn_management" / "doctype"
ROLE_JSON = APP_ROOT / "yarn_management" / "fixtures" / "role.json"
PRINT_HTML = (
	APP_ROOT
	/ "yarn_management"
	/ "yarn_management"
	/ "print_format"
	/ "yarn_shade_lot_card_a4"
	/ "yarn_shade_lot_card_a4.html"
)
COMMON_JS = APP_ROOT / "yarn_management" / "public" / "js" / "yarn_common.js"
HOME_JS = APP_ROOT / "yarn_management" / "public" / "js" / "yarn_home.js"

FORBIDDEN_META_FIELDNAMES = {"process", "fields", "permissions", "status"}


class TestYarnSchema(unittest.TestCase):
	def test_all_doctype_json_valid_and_safe(self):
		json_files = sorted(DOCTYPE_ROOT.glob("*/*.json"))
		self.assertEqual(len(json_files), 16)
		for jf in json_files:
			data = json.loads(jf.read_text(encoding="utf-8"))
			self.assertEqual(data["module"], "Yarn Management", msg=f"Bad module in {jf}")
			fieldnames = {f["fieldname"] for f in data.get("fields", [])}
			overlap = fieldnames & FORBIDDEN_META_FIELDNAMES
			self.assertFalse(overlap, msg=f"Meta-colliding fieldnames {overlap} in {jf}")

	def test_roles_seeds_and_trilingual_home(self):
		roles = json.loads(ROLE_JSON.read_text(encoding="utf-8"))
		self.assertEqual({r["role_name"] for r in roles}, set(ALL_YARN_ROLES))
		self.assertGreaterEqual(len(DEFAULT_FIBER_STANDARDS), 15)
		self.assertGreaterEqual(len(DEFAULT_YARN_DEFECTS), 12)
		self.assertGreaterEqual(len(DEFAULT_YARN_SHELF_LOCATIONS), 32)

		common_text = COMMON_JS.read_text(encoding="utf-8")
		for row in WORK_GROUP_ROWS:
			for g in row:
				self.assertIn(f'"{g}"', common_text)

		home_text = HOME_JS.read_text(encoding="utf-8")
		self.assertEqual(len(HOME_CARDS), 10)
		for card in HOME_CARDS:
			self.assertIn(card["zh"], home_text)
			self.assertIn(card["en"], home_text)
			self.assertIn(card["km"], home_text)

		print_text = PRINT_HTML.read_text(encoding="utf-8")
		self.assertIn("@page", print_text)
		self.assertIn("A4 portrait", print_text)

	def test_photo_compression_and_shared_camera_delegation(self):
		common_text = COMMON_JS.read_text(encoding="utf-8")
		self.assertIn("100 * 1024", common_text)
		self.assertIn("compressImageToMaxBytes", common_text)
		self.assertIn("window.ErpPhotoCompress.compressFile", common_text)
		self.assertIn("window.ErpCamera.uploadFile", common_text)
		shared = (COMMON_JS.parent / "photo_compress.js").read_text(encoding="utf-8")
		self.assertIn("createImageBitmap", shared)
		shared_cam = (COMMON_JS.parent / "photo_camera.js").read_text(encoding="utf-8")
		self.assertIn("XMLHttpRequest", shared_cam)
		self.assertIn("erp-cam-album", shared_cam)

		shade_js = (DOCTYPE_ROOT / "yarn_shade_lot_card" / "yarn_shade_lot_card.js").read_text(encoding="utf-8")
		self.assertIn("window.ErpCamera.open", shade_js)

		qi_js = (DOCTYPE_ROOT / "yarn_quality_inspection" / "yarn_quality_inspection.js").read_text(encoding="utf-8")
		self.assertIn("window.ErpCamera.open", qi_js)

		hooks_text = (APP_ROOT / "yarn_management" / "hooks.py").read_text(encoding="utf-8")
		self.assertIn("yarn_common.js?v=9", hooks_text)
		self.assertIn("yarn_home.js?v=3", hooks_text)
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
