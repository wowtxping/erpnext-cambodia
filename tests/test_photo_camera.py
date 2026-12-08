"""Unified ErpCamera module, Huawei camera persistence, gallery picker, and bug-fix tests."""

import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PHOTO_APPS = (
	"knitwear_qc",
	"knitwear_piece_rate",
	"accessories_management",
	"yarn_management",
	"transit_warehouse",
)
CAMERA_JS = ROOT / "scripts/shared_js/photo_camera.js"
ANDROID_MAIN = ROOT / "android/app/src/main/java/com/example/erp/MainActivity.kt"


class SharedCameraSyncTests(unittest.TestCase):
	def test_sync_check_passes(self):
		res = subprocess.run(
			[sys.executable, str(ROOT / "scripts/sync_shared_js.py"), "--check"],
			capture_output=True,
			text=True,
		)
		self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

	def test_all_five_apps_load_photo_camera_after_photo_compress(self):
		for app in PHOTO_APPS:
			hooks = (ROOT / "apps" / app / app / "hooks.py").read_text(encoding="utf-8")
			self.assertRegex(hooks, r'_shared_js\("photo_compress\.js\?v=\d+"\)', app)
			self.assertRegex(hooks, r'_shared_js\("photo_camera\.js(?:\?v=\d+)?"\)', app)
			self.assertLess(hooks.index("photo_compress.js"), hooks.index("photo_camera.js"), app)

	def test_shared_camera_is_brand_free(self):
		text = CAMERA_JS.read_text(encoding="utf-8").lower()
		self.assertNotIn("knitwear_", text)
	def test_all_callers_use_erp_camera_and_no_legacy_bugs(self):
		data = json.loads((ROOT / "fixtures/customisations.json").read_text(encoding="utf-8"))
		scripts = {c["name"]: c["script"] for c in data["Client Script"]}
		self.assertIn("window.ErpCamera.open", scripts["QC Defect Log: camera"])
		self.assertIn("window.ErpCamera.open", scripts["Quality Inspection: pre-production meeting"])
		self.assertNotIn('input.capture = "environment"', scripts["Quality Inspection: pre-production meeting"])

		sp_js = (ROOT / "apps/knitwear_qc/knitwear_qc/public/js/qc_special_process.js").read_text(encoding="utf-8")
		self.assertIn("window.ErpCamera.open", sp_js)
		self.assertNotIn("new Function(src)", sp_js)

		defects_js = (ROOT / "apps/knitwear_qc/knitwear_qc/public/js/qc_report_defects.js").read_text(encoding="utf-8")
		self.assertIn("window.ErpCamera.open", defects_js)

		pra_js = (
			ROOT
			/ "apps/knitwear_piece_rate/knitwear_piece_rate/knitwear_piece_rate/doctype/style_piece_rate_approval/style_piece_rate_approval.js"
		).read_text(encoding="utf-8")
		self.assertIn("window.ErpCamera.open", pra_js)
		self.assertNotIn("navigator.mediaDevices.getUserMedia", pra_js)

		transit_js = (
			ROOT / "apps/transit_warehouse/transit_warehouse/transit_warehouse/page/transit_home/transit_home.js"
		).read_text(encoding="utf-8")
		self.assertIn("window.ErpCamera.open", transit_js)
		self.assertNotIn("catch (e) { blob = file; }", transit_js)

		yarn_qi = (
			ROOT / "apps/yarn_management/yarn_management/yarn_management/doctype/yarn_quality_inspection/yarn_quality_inspection.js"
		).read_text(encoding="utf-8")
		self.assertIn("window.ErpCamera.open", yarn_qi)

		cam_js = CAMERA_JS.read_text(encoding="utf-8")
		self.assertIn("isPrivate: true", cam_js)
		self.assertIn('cfg.isPrivate === false ? "0" : "1"', cam_js)
		for p in (
			ROOT / "apps/knitwear_qc/knitwear_qc/public/js/qc_special_process.js",
			ROOT / "apps/knitwear_qc/knitwear_qc/public/js/qc_report_defects.js",
			ROOT / "apps/knitwear_piece_rate/knitwear_piece_rate/knitwear_piece_rate/doctype/style_piece_rate_approval/style_piece_rate_approval.js",
			ROOT / "apps/accessories_management/accessories_management/public/js/accessories_common.js",
			ROOT / "apps/accessories_management/accessories_management/accessories_management/doctype/accessory_trim_card/accessory_trim_card.js",
			ROOT / "apps/accessories_management/accessories_management/accessories_management/page/accessories_defective/accessories_defective.js",
			ROOT / "apps/yarn_management/yarn_management/public/js/yarn_common.js",
			ROOT / "apps/yarn_management/yarn_management/yarn_management/doctype/yarn_shade_lot_card/yarn_shade_lot_card.js",
			ROOT / "apps/yarn_management/yarn_management/yarn_management/doctype/yarn_quality_inspection/yarn_quality_inspection.js",
			ROOT / "apps/transit_warehouse/transit_warehouse/transit_warehouse/page/transit_home/transit_home.js",
		):
			self.assertNotIn("isPrivate: false", p.read_text(encoding="utf-8"), str(p))
		self.assertNotIn("isPrivate: false", scripts["QC Defect Log: camera"])
		self.assertNotIn("isPrivate: false", scripts["Quality Inspection: pre-production meeting"])


class AndroidGalleryPickerTests(unittest.TestCase):
	def test_android_opens_gallery_for_image_only_non_capture_inputs(self):
		kt = ANDROID_MAIN.read_text(encoding="utf-8")
		self.assertIn("MediaStore.ACTION_PICK_IMAGES", kt)
		self.assertIn("Intent.ACTION_PICK, MediaStore.Images.Media.EXTERNAL_CONTENT_URI", kt)
		self.assertIn("buildImagePickerIntents", kt)
		self.assertIn("isSafePickedImageUri", kt)
		self.assertIn("data.clipData", kt)


class BackgroundUploadTests(unittest.TestCase):
	"""完成即关框 + 后台上传 + 只写照片字段（2026-12-08）。"""

	def test_camera_has_tray_save_guard_and_photo_field_helper(self):
		js = CAMERA_JS.read_text(encoding="utf-8")
		for token in (
			"function queueUpload(",
			"function installSaveGuard(",
			"function photoField(",
			"function savePhotoField(",
			'".photo_store.set_photo_field"',
			"beforeunload",
			"erp-photo-tray",
			"erp-photo-uploading",
			"waitForUploads",
			'frappe.show_alert({ message: cfg.doneMessage || t("已保存"), indicator: "green" }, DONE_TOAST_SECONDS)',
			"var DONE_TOAST_SECONDS = 1;",
			"function muteSuccessToasts(",
			"detachUpload",
		):
			self.assertIn(token, js)

	def test_every_camera_caller_uploads_in_background(self):
		callers = [
			"apps/knitwear_qc/knitwear_qc/public/js/qc_report_defects.js",
			"apps/knitwear_qc/knitwear_qc/public/js/qc_special_process.js",
			"apps/knitwear_piece_rate/knitwear_piece_rate/knitwear_piece_rate/doctype/style_piece_rate_approval/style_piece_rate_approval.js",
			"apps/yarn_management/yarn_management/yarn_management/doctype/yarn_shade_lot_card/yarn_shade_lot_card.js",
		]
		for rel in callers:
			self.assertIn("window.ErpCamera.photoField(frm", (ROOT / rel).read_text(encoding="utf-8"), rel)
		for rel in (
			"apps/accessories_management/accessories_management/public/js/accessories_common.js",
			"apps/accessories_management/accessories_management/accessories_management/page/accessories_defective/accessories_defective.js",
			"apps/accessories_management/accessories_management/accessories_management/doctype/accessory_trim_card/accessory_trim_card.js",
			"apps/yarn_management/yarn_management/yarn_management/doctype/yarn_quality_inspection/yarn_quality_inspection.js",
			"apps/transit_warehouse/transit_warehouse/transit_warehouse/page/transit_home/transit_home.js",
		):
			self.assertIn("background: true", (ROOT / rel).read_text(encoding="utf-8"), rel)
		data = json.loads((ROOT / "fixtures/customisations.json").read_text(encoding="utf-8"))
		scripts = {c["name"]: c["script"] for c in data["Client Script"]}
		self.assertIn("window.ErpCamera.photoField(frm", scripts["QC Defect Log: camera"])
		self.assertIn("window.ErpCamera.photoField(frm", scripts["Quality Inspection: pre-production meeting"])

	def test_transit_waits_for_photos_before_saving(self):
		js = (ROOT / "apps/transit_warehouse/transit_warehouse/transit_warehouse/page/transit_home/transit_home.js").read_text(encoding="utf-8")
		self.assertEqual(js.count("await tw_photos_ready(this.photos);"), 2)

	def test_photo_store_copied_into_every_photo_app(self):
		src = (ROOT / "scripts/shared_py/photo_store.py").read_text(encoding="utf-8")
		for app in PHOTO_APPS:
			self.assertEqual((ROOT / "apps" / app / app / "photo_store.py").read_text(encoding="utf-8"), src, app)
		self.assertNotIn("knitwear_", src.lower())


class PhotoStoreServerTests(unittest.TestCase):
	def _load(self, files, user="qc@example.com"):
		import importlib.util
		import types

		fake = types.ModuleType("frappe")
		fake.session = types.SimpleNamespace(user=user)
		fake.whitelist = lambda **kw: (lambda fn: fn)
		fake.calls = []

		class Throw(Exception):
			pass

		def throw(msg, *a, **k):
			raise Throw(msg)

		fake.throw = throw
		fake._ = lambda m: m
		fake.get_all = lambda dt, filters=None, fields=None, limit=None: [
			types.SimpleNamespace(**f) for f in files if f["file_url"] == filters["file_url"]
		]
		fake.db = types.SimpleNamespace(set_value=lambda *a, **k: fake.calls.append(("set_value", a)))

		class Meta:
			def __init__(self, fields):
				self.fields = fields

			def get_field(self, name):
				return types.SimpleNamespace(fieldtype=self.fields[name]) if name in self.fields else None

		class Row(dict):
			def __init__(self, doctype, name, fields):
				super().__init__()
				self.doctype, self.name, self.meta = doctype, name, Meta(fields)

			def set(self, k, v):
				self[k] = v

		parent = Row("QC Report", "R-1", {"defect_photo_1": "Attach Image", "remarks": "Int"})
		child = Row("QC Special Process Defect", "row1", {"photo": "Attach Image"})
		parent.modified = "2026-12-08 12:00:00.000001"
		parent.get_all_children = lambda: [child]
		parent.check_permission = lambda perm: fake.calls.append(("perm", perm))
		parent.save = lambda: fake.calls.append(("save",))
		fake.get_doc = lambda dt, name: parent
		spec = importlib.util.spec_from_file_location("photo_store_t", ROOT / "scripts/shared_py/photo_store.py")
		mod = importlib.util.module_from_spec(spec)
		sys.modules["frappe"] = fake
		try:
			spec.loader.exec_module(mod)
		finally:
			del sys.modules["frappe"]
		mod.frappe = fake
		return mod, fake, parent, child, Throw

	def test_writes_parent_field_saves_and_attaches(self):
		files = [{"name": "F1", "file_url": "/private/files/a.jpg", "owner": "qc@example.com", "attached_to_doctype": None, "attached_to_name": None}]
		mod, fake, parent, child, _ = self._load(files)
		res = mod.set_photo_field("QC Report", "R-1", "defect_photo_1", "/private/files/a.jpg")
		self.assertEqual(parent["defect_photo_1"], "/private/files/a.jpg")
		self.assertEqual(res["modified"], parent.modified)
		self.assertIn(("perm", "write"), fake.calls)
		self.assertIn(("save",), fake.calls)
		self.assertTrue(any(c[0] == "set_value" for c in fake.calls))

	def test_writes_child_row(self):
		files = [{"name": "F1", "file_url": "/private/files/b.jpg", "owner": "x@example.com", "attached_to_doctype": "QC Report", "attached_to_name": "R-1"}]
		mod, fake, parent, child, _ = self._load(files)
		mod.set_photo_field("QC Report", "R-1", "photo", "/private/files/b.jpg", "QC Special Process Defect", "row1")
		self.assertEqual(child["photo"], "/private/files/b.jpg")
		self.assertFalse(any(c[0] == "set_value" for c in fake.calls))

	def test_rejects_foreign_file_bad_url_wrong_field_and_missing_row(self):
		files = [{"name": "F1", "file_url": "/private/files/c.jpg", "owner": "other@example.com", "attached_to_doctype": "Other", "attached_to_name": "X"}]
		mod, fake, parent, child, Throw = self._load(files)
		with self.assertRaises(Throw):
			mod.set_photo_field("QC Report", "R-1", "defect_photo_1", "/private/files/c.jpg")
		with self.assertRaises(Throw):
			mod.set_photo_field("QC Report", "R-1", "defect_photo_1", "blob:https://x/1")
		with self.assertRaises(Throw):
			mod.set_photo_field("QC Report", "R-1", "remarks", "/private/files/c.jpg")
		with self.assertRaises(Throw):
			mod.set_photo_field("QC Report", "R-1", "photo", "/private/files/c.jpg", "QC Special Process Defect", "nope")
		self.assertNotIn(("save",), fake.calls)


class GalleryAndCleanupTests(unittest.TestCase):
	"""照片弹窗左右切换 + 删除/重拍后服务器删除旧照片（2026-12-08）。"""

	def test_gallery_has_buttons_keys_and_swipe(self):
		js = CAMERA_JS.read_text(encoding="utf-8")
		for token in ("function openGallery(", "openGallery: openGallery", "touchstart", "touchend", "ArrowLeft", "ArrowRight", "erp-gal-dot"):
			self.assertIn(token, js)

	def test_new_row_full_save_failure_is_not_reported_as_saved(self):
		js = CAMERA_JS.read_text(encoding="utf-8")
		body = js[js.index("function saveWholeForm("):js.index("function savePhotoField(")]
		for token in ("check_mandatory(frm)", "r && r.exc", "reject(new Error(", '"Save"'):
			self.assertIn(token, body)
		self.assertIn("return saveWholeForm(frm);", js)
		self.assertNotIn("return frm.save();", js)

	def test_every_qc_photo_preview_uses_gallery(self):
		for rel in (
			"apps/knitwear_qc/knitwear_qc/public/js/qc_report_defects.js",
			"apps/knitwear_qc/knitwear_qc/public/js/qc_special_process.js",
			"apps/accessories_management/accessories_management/accessories_management/page/accessories_qc/accessories_qc.js",
		):
			self.assertIn("window.ErpCamera.openGallery(", (ROOT / rel).read_text(encoding="utf-8"), rel)
		data = json.loads((ROOT / "fixtures/customisations.json").read_text(encoding="utf-8"))
		scripts = {c["name"]: c["script"] for c in data["Client Script"]}
		self.assertIn("window.ErpCamera.openGallery(items, start", scripts["Quality Inspection: tablet grid"])
		self.assertNotIn("doneMessage", scripts["QC Defect Log: camera"])

	def test_unused_camera_photos_are_deleted_on_save(self):
		src = (ROOT / "scripts/shared_py/signature_store.py").read_text(encoding="utf-8")
		self.assertIn("delete_unused_photos(doc, wanted)", src)
		body = src.split("def attach_private_files", 1)[1].split("\ndef ", 1)[0]
		self.assertLess(body.index("delete_unused_photos(doc, wanted)"), body.index("if not wanted:"))
		import re as _re
		pat = _re.search(r'CAMERA_FILE_RE = re.compile\(r"(.+?)", re.IGNORECASE\)', src).group(1)
		rx = _re.compile(pat, _re.IGNORECASE)
		self.assertTrue(rx.search("defect_QC-WJ-2026-0001_1796710734107.jpg"))
		self.assertTrue(rx.search("sample_front_ST-1_1796710734107.jpg"))
		self.assertFalse(rx.search("IMG_20261208_123456.jpg"))
		self.assertFalse(rx.search("signature_qc_1796710734107.png"))
		self.assertFalse(rx.search("report.pdf"))


@unittest.skipUnless(shutil.which("node"), "node not installed")
class CameraNodeRuntimeTests(unittest.TestCase):
	def test_huawei_lens_persistence_album_attrs_and_strict_limit(self):
		out = subprocess.run(
			["node", str(ROOT / "tests/photo_camera_node.cjs")],
			capture_output=True,
			text=True,
			check=True,
		).stdout
		res = json.loads(out)
		self.assertTrue(res["ok"], res)


if __name__ == "__main__":
	unittest.main()
