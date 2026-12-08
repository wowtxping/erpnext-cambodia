"""质检单：主管签名前可以退回，退回后变为草稿（离线检查）。"""

import ast
import json
import pathlib
import sys
import types
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
QC_APP = ROOT / "apps" / "knitwear_qc" / "knitwear_qc"
API = QC_APP / "qc_return.py"
FIXTURES = ROOT / "fixtures" / "customisations.json"


def _load_module():
	fake = types.ModuleType("frappe")
	fake.whitelist = lambda **kw: (lambda fn: fn)
	saved = sys.modules.get("frappe")
	sys.modules["frappe"] = fake
	sys.path.insert(0, str(ROOT / "apps" / "knitwear_qc"))
	try:
		sys.modules.pop("knitwear_qc.qc_return", None)
		from knitwear_qc import qc_return
		return qc_return
	finally:
		if saved is None:
			sys.modules.pop("frappe", None)
		else:
			sys.modules["frappe"] = saved


qr = _load_module()


def _cs(name):
	for cs in json.loads(FIXTURES.read_text(encoding="utf-8"))["Client Script"]:
		if cs["name"] == name:
			return cs["script"]
	raise AssertionError(name)


class CanReturnTests(unittest.TestCase):
	SUP = ["Quality Manager"]

	def test_supervisor_can_return_submitted_unsigned(self):
		self.assertIsNone(qr.check_can_return({"docstatus": 1, "supervisor_signature": ""}, self.SUP))
		self.assertIsNone(qr.check_can_return({"docstatus": 1}, ["System Manager"]))

	def test_qc_inspector_cannot_return(self):
		self.assertEqual(
			qr.check_can_return({"docstatus": 1}, ["Quality Inspector"]), qr.NOT_SUPERVISOR_MSG
		)

	def test_only_submitted_can_be_returned(self):
		self.assertEqual(qr.check_can_return({"docstatus": 0}, self.SUP), qr.NOT_SUBMITTED_MSG)
		self.assertEqual(qr.check_can_return({"docstatus": 2}, self.SUP), qr.NOT_SUBMITTED_MSG)
		self.assertEqual(qr.check_can_return(None, self.SUP), qr.NOT_FOUND_MSG)

	def test_cannot_return_after_supervisor_signed(self):
		doc = {"docstatus": 1, "supervisor_signature": "/files/sign_sup.jpg"}
		self.assertEqual(qr.check_can_return(doc, self.SUP), qr.ALREADY_SIGNED_MSG)

	def test_comment_includes_reason_when_given(self):
		self.assertEqual(qr.comment_text("Lin"), qr.COMMENT_PREFIX + ": Lin")
		self.assertIn("退回原因 / Reason: 尺寸没填", qr.comment_text("Lin", " 尺寸没填 "))


class ServerFlowTests(unittest.TestCase):
	src = API.read_text(encoding="utf-8")

	def test_whitelisted_post_only(self):
		self.assertIn('@frappe.whitelist(methods=["POST"])\ndef return_to_draft', self.src)

	def test_parent_and_children_go_back_to_draft_and_qc_signature_cleared(self):
		self.assertIn('updates = {"docstatus": 0}', self.src)
		self.assertEqual(qr.QC_SIGNATURE_FIELDS, ("qc_signature", "qc_signed_by", "qc_signed_on"))
		self.assertIn("set docstatus = 0 where parent = %s and parenttype = %s", self.src)
		self.assertIn("for_update=True", self.src)

	def test_tasks_reopened_and_reference_cleared(self):
		self.assertEqual(qr.TASK_DONE, "已完成 Done")
		self.assertEqual(qr.TASK_IN_PROGRESS, "进行中 In Progress")
		self.assertIn("doc.update_qc_reference()", self.src)
		self.assertIn("notify_update()", self.src)

	def test_task_status_values_exist_in_fixture(self):
		dts = json.loads(FIXTURES.read_text(encoding="utf-8"))["DocType"]
		task = next(d for d in dts if d["name"] == "QC Inspection Task")
		opts = next(f["options"] for f in task["fields"] if f["fieldname"] == "status").split("\n")
		self.assertIn(qr.TASK_DONE, opts)
		self.assertIn(qr.TASK_IN_PROGRESS, opts)

	def test_module_parses(self):
		ast.parse(self.src)


class ClientScriptTests(unittest.TestCase):
	s = _cs("Quality Inspection: supervisor signature")

	def test_return_button_only_before_supervisor_signs(self):
		self.assertIn(
			"return frm.doc.docstatus === 1 && !frm.doc.supervisor_signature && frappe.qc_supervisor_sign.can_sign();",
			self.s,
		)
		self.assertIn('frm.add_custom_button(__("退回 Return")', self.s)
		self.assertIn("qc-top-return", self.s)

	def test_return_calls_server_and_reloads(self):
		self.assertIn('method: "knitwear_qc.qc_return.return_to_draft"', self.s)
		self.assertIn("frm.reload_doc()", self.s)

	def test_draft_shows_return_banner(self):
		self.assertIn("frappe.qc_supervisor_sign.return_intro(frm);", self.s)
		self.assertIn(qr.COMMENT_PREFIX, self.s)
		self.assertIn('frm.set_intro(html, "orange")', self.s)
		# banner runs before the submitted-only early return
		refresh = self.s[self.s.index('frappe.ui.form.on("Quality Inspection"'):]
		self.assertLess(refresh.index("return_intro(frm)"), refresh.index("if (frm.doc.docstatus !== 1) return;"))


if __name__ == "__main__":
	unittest.main()
