import json
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[3]


def _get_cs(name: str) -> str:
    data = json.loads((ROOT / "fixtures" / "customisations.json").read_text(encoding="utf-8"))
    for cs in data.get("Client Script", []):
        if cs.get("name") == name:
            return cs["script"]
    raise AssertionError(f"Client Script {name!r} not found")


class QCSignatureRatioTests(unittest.TestCase):
    def test_all_qi_signature_dialogs_use_the_shared_module(self):
        for cs_name in (
            "Quality Inspection: signature",
            "Quality Inspection: supervisor signature",
            "Quality Inspection: pre-production meeting",
        ):
            s = _get_cs(cs_name)
            self.assertIn("window.ErpSignature.open(", s, cs_name)
            self.assertIn('app: "knitwear_qc"', s, cs_name)
            # 4:3 画布和压缩都在公用模块里；这里不再自己画布导出 480×360 JPEG 或单独上传
            self.assertNotIn("getContext", s, cs_name)
            self.assertNotIn('"image/jpeg", 0.78', s, cs_name)
            self.assertNotIn("qc_pp.upload(dataurl", s, cs_name)

    def test_submit_signature_sends_the_signature_with_the_submit(self):
        s = _get_cs("Quality Inspection: signature")
        self.assertNotIn("跳过 Skip", s)
        self.assertNotIn("__qc_skip_sign", s)
        self.assertNotIn("/api/method/upload_file", s)
        self.assertIn('frm.set_value("qc_signature", res.signature);', s)
        self.assertIn('frm.save("Submit", resolve, null,', s)
        self.assertIn("清除 Clear", s)
        self.assertIn("完成并提交 Sign & Submit", s)

    def test_group_selection_saves_the_draft_before_manual_submit(self):
        s = _get_cs("Quality Inspection: signature")
        self.assertIn("workshop: function (frm)", s)
        self.assertIn("frm.__qc_submit_after_group = true", s)
        self.assertIn("if (!frm.__qc_submit_after_group) return;", s)
        self.assertIn("frappe.hide_msgprint()", s)
        self.assertIn("frm.save().then(function () {", s)
        self.assertIn("组别已保存，请点击提交 / Group saved, please submit", s)
        self.assertLess(s.index("workshop: function (frm)"), s.index("before_submit: function (frm)"))
        # selecting a group only saves the draft; the signature opens on manual submit
        workshop_block = s[s.index("workshop: function (frm)"):s.index("before_submit: function (frm)")]
        self.assertNotIn("frappe.qc_sign.open(frm)", workshop_block)
        self.assertIn("frappe.qc_sign.open(frm)", s[s.index("before_submit: function (frm)"):])

    def test_quality_inspection_submit_skips_confirmation(self):
        s = _get_cs("Quality Inspection: signature")
        self.assertIn("function qc_install_direct_submit(frm)", s)
        self.assertIn("frm.savesubmit = function (btn, callback, on_error)", s)
        self.assertIn("refresh: function (frm) { qc_install_direct_submit(frm); }", s)
        self.assertIn('me.script_manager.trigger("before_submit")', s)
        self.assertNotIn("Permanently Submit", s)

    def test_supervisor_signature_is_one_request_without_reload(self):
        s = _get_cs("Quality Inspection: supervisor signature")
        self.assertIn('frappe.xcall("knitwear_qc.qc_supervisor_sign.supervisor_sign"', s)
        self.assertIn("window.ErpSignature.applyDoc(frm, r && r.doc)", s)
        self.assertNotIn("/api/method/upload_file", s)
        self.assertIn("清除 Clear", s)
        self.assertIn("完成签名 Sign", s)
