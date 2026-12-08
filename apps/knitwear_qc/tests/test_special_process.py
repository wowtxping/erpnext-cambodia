"""特殊工序抽查报告（QA）/ 特殊工序全检报告（生产部）离线检查。"""

import json
import pathlib
import re
import sys
import types
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[3]
QC_APP = ROOT / "apps" / "knitwear_qc" / "knitwear_qc"
DOCTYPE_DIR = QC_APP / "qc_dashboards" / "doctype"
JS = QC_APP / "public" / "js" / "qc_special_process.js"
DEFECTS_JS = QC_APP / "public" / "js" / "qc_report_defects.js"
SIGN_JS = QC_APP / "public" / "js" / "qc_report_signature.js"

sys.path.insert(0, str(ROOT / "apps" / "knitwear_qc"))


def _frappe_stub():
	fake = types.ModuleType("frappe")
	fake._ = lambda s: s
	fake.whitelist = lambda *a, **k: (lambda f: f)
	fake.throw = mock.Mock(side_effect=Exception)
	fake.PermissionError = Exception
	model = types.ModuleType("frappe.model")
	document = types.ModuleType("frappe.model.document")
	document.Document = type("Document", (), {})
	utils = types.ModuleType("frappe.utils")
	utils.cint = lambda v: int(v or 0)
	return {"frappe": fake, "frappe.model": model, "frappe.model.document": document, "frappe.utils": utils}


_mods = _frappe_stub()
with mock.patch.dict(sys.modules, _mods):
	sys.modules.pop("knitwear_qc.special_process", None)
	from knitwear_qc import special_process as sp  # noqa: E402


def _dt(folder):
	return json.loads((DOCTYPE_DIR / folder / f"{folder}.json").read_text(encoding="utf-8"))


class Row(dict):
	__getattr__ = dict.get

	def __setattr__(self, k, v):
		self[k] = v


class DoctypeTests(unittest.TestCase):
	def test_two_submittable_reports_with_shared_tables(self):
		for folder, name in (
			("qc_special_process_spot_check", sp.SPOT_CHECK),
			("qc_special_process_full_inspection", sp.FULL_INSPECTION),
		):
			d = _dt(folder)
			self.assertEqual(d["name"], name)
			self.assertEqual(d["module"], "QC Dashboards")
			self.assertEqual(d["is_submittable"], 1)
			meta = {f["fieldname"]: f for f in d["fields"]}
			self.assertEqual(meta["production_order"]["options"], "Production Order")
			self.assertEqual(meta["process_items"]["options"], "QC Special Process Item")
			self.assertEqual(meta["defect_log"]["options"], "QC Special Process Defect")
			names = [f["fieldname"] for f in d["fields"]]
			i = names.index("supervisor_signature")
			self.assertEqual(names[i - 3:i], ["qc_signature", "qc_signed_by", "qc_signed_on"])
			self.assertLess(names.index("process_items"), names.index("defect_log"))
			roles = {p["role"] for p in d["permissions"]}
			self.assertIn("QC Inspector", roles)
			self.assertIn("Quality Manager", roles)

	def test_photo_formats_differ(self):
		qa = [f["fieldname"] for f in _dt("qc_special_process_spot_check")["fields"]]
		prod = [f["fieldname"] for f in _dt("qc_special_process_full_inspection")["fields"]]
		# QA：每条疵点一张照片（行上的 photo），没有 2 张汇总照片
		self.assertIn("defect_row_photos", qa)
		self.assertNotIn("defect_photo_1", qa)
		# 生产：先疵点后照片，最多 2 张（和巡检报告同一套字段）
		i = prod.index("defect_log")
		self.assertEqual(prod[i + 1:i + 4], ["defect_photos", "defect_photo_1", "defect_photo_2"])
		child = {f["fieldname"]: f for f in _dt("qc_special_process_defect")["fields"]}
		self.assertEqual(child["photo"]["fieldtype"], "Attach Image")
		self.assertEqual(child["defect"]["options"], "QC Defect")
		self.assertIn("special_process", child)

	def test_no_field_named_process(self):
		# AGENTS.md：不要用会遮蔽 Meta 方法的字段名
		for folder in ("qc_special_process_item", "qc_special_process_defect",
				"qc_special_process_spot_check", "qc_special_process_full_inspection"):
			self.assertNotIn("process", [f["fieldname"] for f in _dt(folder)["fields"]], folder)


class LogicTests(unittest.TestCase):
	def test_split_meeting_requirements(self):
		text = "1. 领口要平整\n2、口袋对称；袖口不能起波浪\n\n（3）领口要平整"
		self.assertEqual(sp.split_requirements(text), ["领口要平整", "口袋对称", "袖口不能起波浪"])

	def test_merge_skips_existing_names(self):
		existing = [{"process_name": "D2-上领"}]
		added = sp.merge_processes(existing, [{"process_name": "D2-上领"}, {"process_name": "D3-口袋"}, {"process_name": " "}])
		self.assertEqual([r["process_name"] for r in added], ["D3-口袋"])

	def test_summarize_counts_by_process_and_marks_fail(self):
		processes = [Row(process_name="D2-上领"), Row(process_name="D3-口袋", result=sp.RESULT_PASS), Row(process_name="D4-埋咀")]
		defects = [
			Row(garment_no=1, is_child=0, defect_qty=1, special_process="D2-上领"),
			Row(garment_no=1, is_child=1, defect_qty=2, special_process="D2-上领"),
			Row(garment_no=2, is_child=0, defect_qty=1, special_process="D3-口袋"),
		]
		self.assertEqual(sp.summarize(processes, defects), (2, 4))
		self.assertEqual(processes[0].defect_count, 3)
		self.assertEqual(processes[0].result, sp.RESULT_FAIL)
		self.assertEqual(processes[1].result, sp.RESULT_PASS)  # 检验员已判定的不改
		self.assertEqual(processes[2].defect_count, 0)
		self.assertIsNone(processes[2].result)


class ScriptTests(unittest.TestCase):
	def setUp(self):
		self.src = JS.read_text(encoding="utf-8")

	def test_js_doctypes_match_python(self):
		block = self.src[self.src.index("const DOCTYPES = ["):]
		block = block[:block.index("];")]
		self.assertEqual(re.findall(r'"([^"]+)"', block), list(sp.DOCTYPES))
		block = self.src[self.src.index("const ROW_PHOTO_DOCTYPES = ["):]
		block = block[:block.index("];")]
		self.assertEqual(re.findall(r'"([^"]+)"', block), list(sp.ROW_PHOTO_DOCTYPES))

	def test_start_searches_style_then_loads_processes(self):
		self.assertIn("frappe.qc.bind_production_order_picker", self.src)
		self.assertIn('METHOD + "draft_details"', self.src)
		self.assertIn("frappe.new_doc(doctype", self.src)
		self.assertIn("listview.make_new_doc", self.src)

	def test_qa_rows_reuse_shared_erp_camera(self):
		self.assertIn("window.ErpCamera.open", self.src)
		self.assertNotIn("new Function(src)", self.src)
		self.assertIn("on_added", self.src)

	def test_registers_shared_defect_picker_and_signature(self):
		self.assertIn("frappe.qc_report_defects.register(doctype", self.src)
		self.assertIn('tag_field: "special_process"', self.src)
		self.assertIn("frappe.qc_report_sign.register(doctype)", self.src)
		self.assertIn("frappe.qc_report_defects.register = function", DEFECTS_JS.read_text(encoding="utf-8"))
		self.assertIn("frappe.qc_report_sign.register = ", SIGN_JS.read_text(encoding="utf-8"))

	def test_loaded_after_shared_scripts(self):
		hooks = (QC_APP / "hooks.py").read_text(encoding="utf-8")
		self.assertIn("/assets/knitwear_qc/js/qc_special_process.js", hooks)
		for dep in ("qc_report_defects.js", "qc_report_signature.js", "production_order_picker.js"):
			self.assertLess(hooks.index(dep), hooks.index("qc_special_process.js"))

	def test_server_guards(self):
		src = (QC_APP / "special_process.py").read_text(encoding="utf-8")
		self.assertIn("require_qc_signature(self)", src)
		self.assertIn('frappe.has_permission(doctype, ptype)', src)
		api = (QC_APP / "qc_report_defects.py").read_text(encoding="utf-8")
		self.assertIn("SPECIAL_PROCESS_DOCTYPES", api)


if __name__ == "__main__":
	unittest.main()
