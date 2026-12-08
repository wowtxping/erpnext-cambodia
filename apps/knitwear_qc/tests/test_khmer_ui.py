import csv
import importlib.util
import pathlib
import re
import subprocess
import sys
import types
import unittest

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
ROOT = APP_ROOT.parents[1]
KHMER_UI = APP_ROOT / "knitwear_qc" / "khmer_ui.py"
HOOKS = APP_ROOT / "knitwear_qc" / "hooks.py"
PATCHES = APP_ROOT / "knitwear_qc" / "patches.txt"
KM_CSV = APP_ROOT / "knitwear_qc" / "translations" / "km.csv"
JS = APP_ROOT / "knitwear_qc" / "public" / "js" / "qc_report_khmer.js"
BUILD = ROOT / "scripts" / "i18n" / "build_qc_km.py"
KHMER = re.compile(r"[ក-៿]")
CJK = re.compile(r"[一-鿿]")


def _load_with_fake_frappe():
	official = {"en": {"Save": "Save"}, "km": {"Save": "រក្សាទុក", "Customer": "អតិថិជន"}}
	translate = types.ModuleType("frappe.translate")
	translate.MERGED_TRANSLATION_KEY = "merged_translations"
	translate.get_all_translations = lambda lang: dict(official.get(lang, {}))
	translate.get_translations_from_csv = lambda lang, app: {"日期 Date:QC Knitting Patrol Report": "កាលបរិច្ឆេទ"} if app == "knitwear_qc" else {"Save": "រក្សាទុក"}
	translate.get_user_translations = lambda lang: {}

	class _Cache:
		def __init__(self):
			self.store = {}

		def hget(self, key, field, generator=None):
			if (key, field) not in self.store:
				self.store[(key, field)] = generator()
			return self.store[(key, field)]

	frappe = types.ModuleType("frappe")
	frappe.translate = translate
	frappe.cache = _Cache()
	frappe.get_installed_apps = lambda _ensure_on_bench=False: ["frappe", "erpnext", "knitwear_qc"]
	sys.modules["frappe"] = frappe
	sys.modules["frappe.translate"] = translate
	spec = importlib.util.spec_from_file_location("khmer_ui_test", KHMER_UI)
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod, translate


class KhmerUiTests(unittest.TestCase):
	def tearDown(self):
		sys.modules.pop("frappe", None)
		sys.modules.pop("frappe.translate", None)

	def test_khmer_loads_only_our_translations_and_other_languages_unchanged(self):
		mod, translate = _load_with_fake_frappe()
		mod.install()
		mod.install()  # idempotent
		km = translate.get_all_translations("km")
		self.assertNotIn("Save", km)  # 官方 km 翻译不加载，通用界面保持英文
		self.assertNotIn("Customer", km)
		self.assertEqual(km["日期 Date:QC Knitting Patrol Report"], "កាលបរិច្ឆេទ")
		self.assertEqual(translate.get_all_translations("en"), {"Save": "Save"})

	def test_hooks_patch_and_js_are_wired(self):
		hooks = HOOKS.read_text(encoding="utf-8")
		self.assertIn('"knitwear_qc.khmer_ui.install"', hooks.split("before_request = ", 1)[1].split("\n", 1)[0])
		self.assertIn('before_job = ["knitwear_qc.khmer_ui.install"]', hooks)
		self.assertIn("/assets/knitwear_qc/js/qc_report_khmer.js", hooks)
		self.assertIn("knitwear_qc.patches.enable_khmer_language", PATCHES.read_text(encoding="utf-8"))
		js = JS.read_text(encoding="utf-8")
		self.assertIn("check_item", js)
		self.assertIn("escape_html", js)

	def test_km_csv_is_generated_and_complete(self):
		out = subprocess.run([sys.executable, str(BUILD), "--check"], capture_output=True, text=True)
		self.assertEqual(out.returncode, 0, out.stdout + out.stderr)

	def test_km_csv_rows_are_khmer_then_chinese_and_keep_placeholders(self):
		with open(KM_CSV, encoding="utf-8", newline="") as f:
			rows = list(csv.reader(f))
		self.assertGreater(len(rows), 300)
		for src, text, ctx in rows:
			m = CJK.search(text)
			km, _, zh = text[: m.start()].rpartition(" / ") if m else (text, "", "")
			zh = text[len(km) + 3 :] if m else ""
			self.assertTrue(KHMER.search(km), src)
			self.assertFalse(CJK.search(km), src)
			# 柬文后跟中文（方便主管用中文教员工）；源字符串有中文就必须带上
			self.assertEqual(bool(CJK.search(src)), bool(zh), src)
			if zh and zh not in ("疵品编号", "退回原因（选填）", "-- 选择质检模板 --"):
				self.assertTrue(src.startswith(zh), src)  # 只去掉源字符串后面的英文
			self.assertEqual(set(re.findall(r"\{\d\}", src)), set(re.findall(r"\{\d\}", km)), src)
			if zh:
				self.assertEqual(set(re.findall(r"\{\d\}", zh)), set(re.findall(r"\{\d\}", src)), src)

	def test_bilingual_examples(self):
		with open(KM_CSV, encoding="utf-8", newline="") as f:
			got = {(r[0], r[2]): r[1] for r in csv.reader(f)}
		self.assertEqual(got[("前片", "QC Panel Defect")], "ផ្ទាំងអាវខាងមុខ / 前片")
		self.assertEqual(got[("QC签名 QC Signature", "QC Knitting Patrol Report")], "ហត្ថលេខា QC / QC签名")
		self.assertEqual(got[("QC Signature", "")], "ហត្ថលេខា QC")

	def test_labels_are_scoped_to_qc_doctypes(self):
		with open(KM_CSV, encoding="utf-8", newline="") as f:
			ctxs = {r[2] for r in csv.reader(f) if r[2]}
		self.assertIn("Quality Inspection", ctxs)
		self.assertIn("QC Knitting Patrol Report", ctxs)
		for ctx in ctxs:
			self.assertTrue(
				ctx.startswith(("QC ", "Quality Inspection"))
				or ctx in ("Accessory Quality Inspection", "Accessory Defect Log", "Yarn Quality Inspection", "Yarn Defect Log"),
				ctx,
			)
		self.assertIn("Accessory Quality Inspection", ctxs)
		self.assertIn("Yarn Quality Inspection", ctxs)


if __name__ == "__main__":
	unittest.main()
