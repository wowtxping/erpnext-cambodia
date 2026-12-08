"""QC 巡检报告：添加疵品/疵点（不拍照）+ 最多 2 张疵点照片（离线检查）。"""

import json
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
QC_APP = ROOT / "apps" / "knitwear_qc" / "knitwear_qc"
JS = QC_APP / "public" / "js" / "qc_report_defects.js"
API = QC_APP / "qc_report_defects.py"
FIXTURES = ROOT / "fixtures" / "customisations.json"

sys.path.insert(0, str(ROOT / "apps" / "knitwear_qc"))
from knitwear_qc.qc_report_signature import REPORT_DOCTYPES  # noqa: E402


def _doctypes():
	return {d["name"]: d for d in json.loads(FIXTURES.read_text(encoding="utf-8"))["DocType"]}


class ReportDefectFixtureTests(unittest.TestCase):
	def test_every_report_has_defect_table_then_photo_fields(self):
		by_name = _doctypes()
		for name in REPORT_DOCTYPES:
			fields = by_name[name]["fields"]
			names = [f["fieldname"] for f in fields]
			i = names.index("defect_log")
			self.assertEqual(names[i - 1], "defect_section", name)
			self.assertEqual(names[i + 1:i + 4], ["defect_photos", "defect_photo_1", "defect_photo_2"], name)
			self.assertLess(i, names.index("result_section"), name)
			meta = {f["fieldname"]: f for f in fields}
			self.assertEqual(meta["defect_log"]["fieldtype"], "Table", name)
			self.assertEqual(meta["defect_log"]["options"], "QC Panel Defect", name)
			self.assertEqual(meta["defect_photos"]["fieldtype"], "HTML", name)
			for f in ("defect_photo_1", "defect_photo_2"):
				self.assertEqual(meta[f]["fieldtype"], "Attach Image", (name, f))
				self.assertEqual(meta[f]["hidden"], 1, (name, f))
			self.assertEqual(names.count("defect_log"), 1, name)


class ReportDefectScriptTests(unittest.TestCase):
	def setUp(self):
		self.src = JS.read_text(encoding="utf-8")

	def test_doctype_list_matches_reports(self):
		block = self.src[self.src.index("const DEFAULT_PROCESS = {"):]
		block = block[:block.index("};")]
		self.assertEqual(set(re.findall(r'"(QC [^"]+)":', block)), set(REPORT_DOCTYPES))

	def test_picking_a_defect_does_not_open_camera(self):
		self.assertNotIn("qc_camera", self.src)
		self.assertNotIn("getUserMedia", self.src)
		self.assertNotIn('capture="', self.src)  # 选择文件时可拍照也可选相册

	def test_two_buttons_like_quality_inspection(self):
		for token in ("添加疵品", "Add Garment", "添加疵点", "Add Defect", "grid.add_custom_button"):
			self.assertIn(token, self.src)

	def test_photo_button_limit_two_and_preview(self):
		self.assertIn('const PHOTO_FIELDS = ["defect_photo_1", "defect_photo_2"];', self.src)
		self.assertIn("添加照片", self.src)
		self.assertIn('urls.length >= 2 ? " disabled" : ""', self.src)
		self.assertIn("window.ErpCamera.open", self.src)
		self.assertIn("const PHOTO_MAX_BYTES = 100 * 1024;", self.src)  # 和其他照片一样 100 KB
		self.assertIn("function open_preview(frm, index)", self.src)
		self.assertIn(".qcr-thumb[data-idx]", self.src)

	def test_picker_uses_permission_safe_api(self):
		self.assertIn("knitwear_qc.qc_report_defects.get_defect_options", self.src)
		api = API.read_text(encoding="utf-8")
		self.assertIn("@frappe.whitelist()", api)
		# 18 类巡检报告 + 特殊工序抽查/全检 + 质检单（生产组显示疵点名称）
		self.assertIn("if doctype not in (QI, *REPORT_DOCTYPES, *SPECIAL_PROCESS_DOCTYPES):", api)
		self.assertIn('frappe.has_permission(doctype, "read")', api)


if __name__ == "__main__":
	unittest.main()
