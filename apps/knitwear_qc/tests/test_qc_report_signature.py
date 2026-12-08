"""QC 巡检/测试/核查报告必须先 QC 触屏签名才能提交（离线检查）。"""

import ast
import json
import pathlib
import re
import sys
import types
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
QC_APP = ROOT / "apps" / "knitwear_qc" / "knitwear_qc"
JS = QC_APP / "public" / "js" / "qc_report_signature.js"
FIXTURES = ROOT / "fixtures" / "customisations.json"

sys.path.insert(0, str(ROOT / "apps" / "knitwear_qc"))
from knitwear_qc import qc_report_signature as sig  # noqa: E402


def _fixtures():
	return json.loads(FIXTURES.read_text(encoding="utf-8"))


class FakeDoc(dict):
	def __init__(self, doctype, **kw):
		super().__init__(**kw)
		self.doctype = doctype

	def __getattr__(self, key):
		return self.get(key)

	def __setattr__(self, key, value):
		if key == "doctype":
			object.__setattr__(self, key, value)
		else:
			self[key] = value


class Thrown(Exception):
	pass


def _fake_frappe(fields):
	fake = types.ModuleType("frappe")

	def throw(msg, title=None):
		raise Thrown(msg)

	fake.throw = throw
	fake.session = types.SimpleNamespace(user="qc@example.com")
	fake.get_meta = lambda doctype: types.SimpleNamespace(has_field=lambda f: f in fields)
	fake.utils = types.SimpleNamespace(now_datetime=lambda: "2026-12-04 10:00:00")
	return fake


class ReportListTests(unittest.TestCase):
	def test_every_submittable_qc_report_requires_signature(self):
		submittable = {
			dt["name"] for dt in _fixtures()["DocType"]
			if dt.get("is_submittable") and not dt.get("istable")
		}
		self.assertEqual(submittable, set(sig.REPORT_DOCTYPES))

	def test_js_list_matches_python_list(self):
		js = JS.read_text(encoding="utf-8")
		block = js[js.index("const REPORT_DOCTYPES = ["):]
		block = block[:block.index("];")]
		self.assertEqual(re.findall(r'"([^"]+)"', block), list(sig.REPORT_DOCTYPES))

	def test_hooks_register_asset_and_before_submit(self):
		hooks = (QC_APP / "hooks.py").read_text(encoding="utf-8")
		self.assertIn("/assets/knitwear_qc/js/qc_report_signature.js?v=1", hooks)
		self.assertLess(hooks.index('_shared_js("signature_compact.js")'), hooks.index("js/qc_report_signature.js"))
		self.assertNotIn("js/signature_pad.js", hooks)
		# 签名 data URL 随提交请求一起发，保存前在后台存成文件
		self.assertEqual(hooks.count('"before_validate": "knitwear_qc.signature_store.store_inline_signatures"'), 3)
		self.assertIn("for doctype in QC_REPORT_DOCTYPES", hooks)
		self.assertEqual(hooks.count('"before_submit": "knitwear_qc.qc_report_signature.require_qc_signature"'), 2)
		ast.parse(hooks)


class FixtureFieldTests(unittest.TestCase):
	def test_each_report_has_read_only_qc_signature_fields_before_supervisor(self):
		by_name = {dt["name"]: dt for dt in _fixtures()["DocType"]}
		for name in sig.REPORT_DOCTYPES:
			fields = [f["fieldname"] for f in by_name[name]["fields"]]
			i = fields.index("supervisor_signature")
			self.assertEqual(fields[i - 3:i], ["qc_signature", "qc_signed_by", "qc_signed_on"], name)
			meta = {f["fieldname"]: f for f in by_name[name]["fields"]}
			self.assertEqual(meta["qc_signature"]["fieldtype"], "Attach Image", name)
			self.assertEqual(meta["qc_signed_by"]["fieldtype"], "Link", name)
			self.assertEqual(meta["qc_signed_by"]["options"], "User", name)
			self.assertEqual(meta["qc_signed_on"]["fieldtype"], "Datetime", name)
			for f in ("qc_signature", "qc_signed_by", "qc_signed_on"):
				self.assertEqual(meta[f]["read_only"], 1, (name, f))
				self.assertEqual(meta[f]["no_copy"], 1, (name, f))  # 修订/复制后要重新签


class ServerGuardTests(unittest.TestCase):
	def setUp(self):
		self._orig = sys.modules.get("frappe")

	def tearDown(self):
		if self._orig is None:
			sys.modules.pop("frappe", None)
		else:
			sys.modules["frappe"] = self._orig

	def _run(self, doc, fields=("qc_signature", "qc_signed_by", "qc_signed_on")):
		sys.modules["frappe"] = _fake_frappe(set(fields))
		sig.require_qc_signature(doc, "before_submit")

	def test_missing_signature_blocks_submit(self):
		with self.assertRaises(Thrown) as cm:
			self._run(FakeDoc("QC Knitting Patrol Report", qc_signature=""))
		self.assertIn("QC 触屏签名", str(cm.exception))

	def test_non_uploaded_signature_is_rejected(self):
		with self.assertRaises(Thrown):
			self._run(FakeDoc("QC Final Inspection", qc_signature="data:image/png;base64,AAAA"))

	def test_signed_report_records_signer_and_time(self):
		doc = FakeDoc("QC Final Inspection", qc_signature="/files/qc_sign_x.jpg")
		self._run(doc)
		self.assertEqual(doc["qc_signed_by"], "qc@example.com")
		self.assertEqual(doc["qc_signed_on"], "2026-12-04 10:00:00")

	def test_quality_inspection_requires_signature_but_meetings_do_not(self):
		with self.assertRaises(Thrown):
			self._run(FakeDoc("Quality Inspection", record_type="验货 Inspection"), fields=("qc_signature",))
		self._run(FakeDoc("Quality Inspection", record_type="产前会 Pre-Production Meeting"), fields=("qc_signature",))
		doc = FakeDoc("Quality Inspection", qc_signature="/private/files/s.jpg")
		self._run(doc, fields=("qc_signature",))
		self.assertNotIn("qc_signed_by", doc)


class FrontEndTests(unittest.TestCase):
	def test_dialog_uses_shared_signature_module(self):
		js = JS.read_text(encoding="utf-8")
		self.assertIn("window.ErpSignature.open(", js)
		self.assertIn('app: "knitwear_qc"', js)
		self.assertIn("清除 Clear", js)
		self.assertIn("完成并提交 Sign & Submit", js)
		# 一次请求：签名随提交一起发，不再单独 upload_file
		self.assertNotIn("/api/method/upload_file", js)
		self.assertIn('save_with_signature(frm, "qc_signature", signature, "Submit")', js)
		self.assertIn("frm.save(action, resolve, null,", js)
		self.assertNotIn("跳过 Skip", js)

	def test_submit_opens_signature_when_unsigned(self):
		js = JS.read_text(encoding="utf-8")
		block = js[js.index("before_submit(frm)"):]
		self.assertIn("if (frm.doc.qc_signature) return;", block)
		self.assertIn("frappe.validated = false;", block)
		self.assertIn("frappe.qc_report_sign.open(frm);", block)
		self.assertIn('me.script_manager.trigger("before_submit")', js)


if __name__ == "__main__":
	unittest.main()
