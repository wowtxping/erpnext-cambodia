"""Shared touch-signature module: copies in sync, every app wires it up, compaction and storage behave.

scripts/shared_js/signature_compact.js  -> the one signature dialog + phone-side compaction + timing
scripts/shared_py/signature_store.py    -> server-side 2-bit PNG + store-in-the-same-request + timing log
"""

import base64
import importlib.util
import io
import re
import subprocess
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SHARED_JS = ROOT / "scripts/shared_js/signature_compact.js"
SHARED_PY = ROOT / "scripts/shared_py/signature_store.py"
APPS = (
	"knitwear_qc",
	"knitwear_piece_rate",
	"accessories_management",
	"yarn_management",
	"transit_warehouse",
	"completion",
	"knitwear_shipping",
)
# apps that store Attach-field signatures as files in before_validate
FILE_STORE_DOCTYPES = {
	"yarn_management": ("Yarn Issue", "Yarn Return", "Yarn Quality Inspection", "Yarn Shade Lot Card", "Yarn Top-up Request"),
	"accessories_management": ("Accessory Issue", "Accessory Return", "Accessory Quality Inspection", "Accessory Trim Card"),
	"completion": ("Completion Order",),
	"knitwear_piece_rate": ("Style Piece Rate Approval",),
}

try:
	from PIL import Image, ImageDraw
except ImportError:  # pragma: no cover
	Image = None


class Thrown(Exception):
	pass


def load_store(fake_frappe):
	with mock.patch.dict(sys.modules, {"frappe": fake_frappe}):
		spec = importlib.util.spec_from_file_location("signature_store_under_test", SHARED_PY)
		module = importlib.util.module_from_spec(spec)
		spec.loader.exec_module(module)
	return module


def fake_frappe():
	frappe = types.ModuleType("frappe")
	frappe._ = lambda text: text
	frappe.whitelist = lambda **kwargs: (lambda fn: fn)
	frappe.session = types.SimpleNamespace(user="qc@example.com")
	frappe.logged = []
	frappe.logger = lambda *a, **k: types.SimpleNamespace(info=frappe.logged.append, setLevel=lambda level: None)

	def throw(msg, *args, **kwargs):
		raise Thrown(msg)

	frappe.throw = throw
	frappe.generate_hash = lambda length=10: "h" * length
	return frappe


def signature_png(size=(1074, 807), transparent=False):
	img = Image.new("RGBA", size, (255, 255, 255, 0 if transparent else 255))
	draw = ImageDraw.Draw(img)
	for i in range(6):
		draw.line([(200 + i * 90, 300), (260 + i * 90, 520), (300 + i * 90, 340)], fill=(15, 23, 42, 255), width=8)
	buf = io.BytesIO()
	img.save(buf, format="PNG")
	return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


class Row(dict):
	def __init__(self, doctype, fields, **values):
		super().__init__(values)
		self.doctype = doctype
		self.meta = types.SimpleNamespace(fields=[types.SimpleNamespace(fieldname=f, fieldtype=t) for f, t in fields])

	def get(self, key, default=None):
		return super().get(key, default)

	def set(self, key, value):
		self[key] = value


class Doc(Row):
	def __init__(self, doctype, fields, children=(), before=None, new=False, **values):
		super().__init__(doctype, fields, **values)
		self.name = "DOC-1"
		self._children = list(children)
		self._before = before
		self._new = new

	def is_new(self):
		return self._new

	def get_doc_before_save(self):
		return self._before

	def get_all_children(self):
		return self._children


class SharedCopiesTest(unittest.TestCase):
	def test_app_copies_match_canonical(self):
		result = subprocess.run(
			[sys.executable, str(ROOT / "scripts/sync_shared_js.py"), "--check"], capture_output=True, text=True
		)
		self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
		for app in APPS:
			self.assertEqual(
				(ROOT / "apps" / app / app / "public/js/signature_compact.js").read_text(encoding="utf-8"),
				SHARED_JS.read_text(encoding="utf-8"),
			)
			self.assertEqual(
				(ROOT / "apps" / app / app / "signature_store.py").read_text(encoding="utf-8"),
				SHARED_PY.read_text(encoding="utf-8"),
			)

	def test_shared_files_are_brand_free(self):
		for path in (SHARED_JS, SHARED_PY):
			text = path.read_text(encoding="utf-8").lower()
			self.assertNotIn("knitwear_", text)
	def test_apps_load_the_dialog(self):
		for app in APPS:
			if app == "knitwear_shipping":
				continue  # no app_include_js; the dispatch form loads it with frappe.require
			hooks = (ROOT / "apps" / app / app / "hooks.py").read_text(encoding="utf-8")
			self.assertIn('_shared_js("signature_compact.js")', hooks, app)
		ship = (
			ROOT / "apps/knitwear_shipping/knitwear_shipping/knitwear_shipping/doctype/export_truck_dispatch/export_truck_dispatch.js"
		).read_text(encoding="utf-8")
		self.assertIn('frappe.require("/assets/knitwear_shipping/js/signature_compact.js"', ship)

	def test_apps_store_signatures_before_validate(self):
		for app, doctypes in FILE_STORE_DOCTYPES.items():
			hooks = (ROOT / "apps" / app / app / "hooks.py").read_text(encoding="utf-8")
			for doctype in doctypes:
				block = re.search(r'"%s": \{(.*?)\}' % re.escape(doctype), hooks, re.S)
				self.assertIsNotNone(block, doctype)
				self.assertIn('"before_validate": "%s.signature_store.store_inline_signatures"' % app, block.group(1))
				# private signatures / photos get attached to the document after saving
				self.assertIn('"on_update": "%s.signature_store.attach_private_files"' % app, block.group(1))

	def test_no_signature_flow_uploads_separately_or_uses_old_480x360_export(self):
		for path in ROOT.glob("apps/*/*/**/*.js"):
			text = path.read_text(encoding="utf-8")
			if "openSignaturePad" in text or "signature" in text.lower():
				self.assertNotRegex(text, r"out\.width = 480;\s*\n\s*out\.height = 360", str(path))
				self.assertNotIn("exportCanvas.width = 480", text, str(path))


class DialogTest(unittest.TestCase):
	def test_two_equal_buttons_and_bilingual_defaults(self):
		js = SHARED_JS.read_text(encoding="utf-8")
		self.assertIn("grid-template-columns:1fr 1fr", js)
		self.assertNotIn("erp-sig-cancel", js)
		self.assertNotIn("flex-grow", js)
		for zh, en in (
			("清除", "Clear"),
			("确认签名", "Confirm"),
			("签名确认", "Signature"),
			("请用手指或鼠标在框内签名", "Please sign with your finger or mouse"),
			("在此签名", "Sign here"),
			("保存中…", "Saving…"),
			("请先签名", "Please sign first"),
		):
			self.assertRegex(js, r'"%s"[^\n]*"%s"' % (re.escape(zh), re.escape(en)), zh)

	def test_english_on_its_own_line(self):
		js = SHARED_JS.read_text(encoding="utf-8")
		self.assertIn(".erp-sig-en{display:block", js)
		self.assertIn('<span class="erp-sig-en">', js)
		self.assertIn("var SPLIT_RE =", js)
		self.assertIn('dlg.$wrapper.find(".modal-title").html(biHtml(', js)
		self.assertNotIn("<small>", js)

	def test_compaction_matches_transit(self):
		js = SHARED_JS.read_text(encoding="utf-8")
		self.assertIn("var MAX_W = 480;", js)
		self.assertIn("var MAX_H = 240;", js)
		self.assertIn("Math.min(3, Math.floor(g / 64)) * 85", js)
		self.assertIn('toDataURL("image/png")', js)


@unittest.skipIf(Image is None, "Pillow not installed")
class ServerStoreTest(unittest.TestCase):
	def setUp(self):
		self.frappe = fake_frappe()
		self.store = load_store(self.frappe)

	def test_compact_png_crops_fits_and_is_two_bit(self):
		for transparent in (False, True):
			raw = self.store.compact_png(self.store.decode_data_url(signature_png(transparent=transparent)))
			with Image.open(io.BytesIO(raw)) as img:
				self.assertLessEqual(img.width, 480)
				self.assertLessEqual(img.height, 240)
				self.assertEqual(img.mode, "P")
				self.assertLessEqual(len(img.getcolors()), 4)
				# cropped to the ink: wider than tall, not the whole 4:3 canvas
				self.assertGreater(img.width / img.height, 1.6)
			self.assertLess(len(raw), 8 * 1024)

	def test_rejects_non_images_and_oversize(self):
		with self.assertRaises(ValueError):
			self.store.decode_data_url("/files/a.png")
		with self.assertRaises(ValueError):
			self.store.compact_png(b"not an image")
		with self.assertRaises(ValueError):
			self.store.decode_data_url("data:image/png;base64," + "A" * (900 * 1024))

	def test_attach_fields_become_files_and_children_too(self):
		saved = []
		self.store.save_signature_file = lambda value, hint="": saved.append(hint) or "/files/%d.png" % len(saved)
		child = Row("Completion Order Entry", [("supervisor_signature", "Attach Image")], supervisor_signature=signature_png())
		doc = Doc(
			"Yarn Issue",
			[("supervisor_signature", "Attach Image"), ("receiver_signature", "Attach Image"), ("remarks", "Small Text")],
			children=[child],
			supervisor_signature=signature_png(),
			receiver_signature="/files/old.png",
			remarks="data:image/png;base64,AAAA",
		)
		self.store.store_inline_signatures(doc)
		self.assertEqual(doc["supervisor_signature"], "/files/1.png")
		self.assertEqual(doc["receiver_signature"], "/files/old.png")
		self.assertEqual(doc["remarks"], "data:image/png;base64,AAAA")  # not a signature field
		self.assertEqual(child["supervisor_signature"], "/files/2.png")
		self.assertEqual(len(self.frappe.logged), 1)

	def test_signature_fields_compact_only_when_changed(self):
		old = signature_png()
		before = Row("Style Piece Rate Approval", [], supervisor_signature=old)
		fields = [("supervisor_signature", "Signature"), ("manager_signature", "Signature")]
		doc = Doc("Style Piece Rate Approval", fields, before=before, supervisor_signature=old, manager_signature=signature_png((800, 600)))
		self.store.store_inline_signatures(doc)
		self.assertEqual(doc["supervisor_signature"], old)  # unchanged → left alone (locked after submit)
		self.assertTrue(doc["manager_signature"].startswith("data:image/png;base64,"))
		self.assertLess(len(doc["manager_signature"]), 12 * 1024)

	def test_bad_signature_throws_friendly_message(self):
		doc = Doc("Yarn Issue", [("supervisor_signature", "Attach Image")], supervisor_signature="data:image/png;base64,AAAA")
		with self.assertRaises(Thrown):
			self.store.store_inline_signatures(doc)

	def test_signature_file_is_private_and_attached_when_asked(self):
		inserted, set_calls = [], []

		class FileDoc(dict):
			def insert(self, ignore_permissions=False):
				self.name = "FILE-1"
				self.file_url = "/private/files/" + self["file_name"]
				inserted.append(dict(self))

		self.frappe.get_doc = lambda d: FileDoc(d)
		self.frappe.db = types.SimpleNamespace(set_value=lambda *a, **k: set_calls.append((a, k)))
		url = self.store.save_signature_file(signature_png(), "qi-supervisor-QA-1")
		self.assertEqual(inserted[0]["is_private"], 1)
		self.assertTrue(url.startswith("/private/files/qi-supervisor-qa-1-"))
		self.assertEqual(set_calls, [])
		self.store.save_signature_file(signature_png(), "x", attach_to=("Quality Inspection", "QA-1", "supervisor_signature"))
		(args, kwargs), = set_calls
		self.assertEqual(args[:2], ("File", "FILE-1"))
		self.assertEqual(args[2], {"attached_to_doctype": "Quality Inspection", "attached_to_name": "QA-1", "attached_to_field": "supervisor_signature"})
		self.assertFalse(kwargs["update_modified"])

	def test_private_urls_in_plain_json_and_text_values(self):
		urls = self.store.private_urls
		self.assertEqual(urls("/private/files/qc photo 1.jpg"), ["/private/files/qc photo 1.jpg"])
		self.assertEqual(urls('["/private/files/a.jpg", "/private/files/b.jpg?fid=1"]'), ["/private/files/a.jpg", "/private/files/b.jpg"])
		self.assertEqual(urls("/files/public.jpg"), [])
		self.assertEqual(urls(None), [])

	def test_attach_private_files_takes_only_own_unattached_files(self):
		queries, set_calls = [], []

		def get_all(doctype, filters=None, fields=None):
			if "file_url" not in filters:
				return []  # delete_unused_photos: no attached camera photos here
			queries.append(filters)
			own = {"/private/files/sig.png": "F-SIG", "/private/files/row.jpg": "F-ROW"}
			return [types.SimpleNamespace(name=own[u], file_url=u) for u in filters["file_url"][1] if u in own]

		self.frappe.get_all = get_all
		self.frappe.db = types.SimpleNamespace(set_value=lambda *a, **k: set_calls.append(a))
		child = Row("QC Defect Log", [("photo", "Attach Image")], photo="/private/files/row.jpg")
		doc = Doc(
			"Quality Inspection",
			[("supervisor_signature", "Attach Image"), ("photos_json", "Long Text"), ("sample_photo", "Attach Image"), ("count", "Int")],
			children=[child],
			supervisor_signature="/private/files/sig.png",
			photos_json='["/private/files/other-user.jpg"]',
			sample_photo="/files/public.jpg",
			count=3,
		)
		self.store.attach_private_files(doc)
		filters = queries[0]
		self.assertEqual(sorted(filters["file_url"][1]), ["/private/files/other-user.jpg", "/private/files/row.jpg", "/private/files/sig.png"])
		self.assertEqual(filters["owner"], "qc@example.com")
		self.assertEqual(filters["attached_to_name"], ["is", "not set"])
		self.assertEqual(filters["is_private"], 1)
		attached = {a[1]: a[2] for a in set_calls}
		self.assertEqual(attached["F-SIG"], {"attached_to_doctype": "Quality Inspection", "attached_to_name": "DOC-1", "attached_to_field": "supervisor_signature"})
		self.assertEqual(attached["F-ROW"], {"attached_to_doctype": "Quality Inspection", "attached_to_name": "DOC-1", "attached_to_field": None})
		# nothing private referenced → no query
		queries.clear()
		self.store.attach_private_files(Doc("Yarn Issue", [("remarks", "Small Text")], remarks="ok"))
		self.assertEqual(queries, [])

	def test_delete_unused_photos_removes_only_unreferenced_camera_files(self):
		deleted = []
		files = [
			types.SimpleNamespace(name="F-KEEP", file_url="/private/files/qc_1733650000001.jpg", file_name="qc_1733650000001.jpg"),
			types.SimpleNamespace(name="F-OLD", file_url="/private/files/qc_1733650000002.jpg", file_name="qc_1733650000002.jpg"),
			types.SimpleNamespace(name="F-JSON", file_url="/private/files/qc_1733650000003.jpg", file_name="qc_1733650000003.jpg"),
			types.SimpleNamespace(name="F-MANUAL", file_url="/private/files/invoice.pdf", file_name="invoice.pdf"),
		]
		self.frappe.get_all = lambda doctype, filters=None, fields=None: files
		self.frappe.delete_doc = lambda doctype, name, **kw: deleted.append(name)
		doc = Doc("QC Knitting Patrol Report", [("notes", "Small Text")], notes='see ["/private/files/qc_1733650000003.jpg"]')
		doc.as_dict = lambda: dict(doc)
		self.store.delete_unused_photos(doc, {"/private/files/qc_1733650000001.jpg"})
		self.assertEqual(deleted, ["F-OLD"])
		deleted.clear()
		self.store.delete_unused_photos(Doc("X", [], new=True), set())
		self.assertEqual(deleted, [])

	def test_log_timing_keeps_only_known_keys(self):
		self.store.log_timing('{"app": "x", "compress_ms": 41.6, "request_ms": 380, "evil": "y", "ok": true}')
		entry = self.frappe.logged[-1]
		self.assertIn('"compress_ms": 41', entry)
		self.assertIn('"request_ms": 380', entry)
		self.assertNotIn("evil", entry)
		self.store.log_timing("not json")


if __name__ == "__main__":
	unittest.main()
