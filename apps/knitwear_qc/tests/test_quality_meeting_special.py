"""产前会议「特殊要求」：字段位置、提交后高亮、PDF 显示。"""
import json
import unittest
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "knitwear_qc"
DOCTYPE_DIR = APP / "qc_dashboards/doctype/quality_meeting"


class SpecialRequirementsTests(unittest.TestCase):
    def test_field_first_in_minutes(self):
        meta = json.loads((DOCTYPE_DIR / "quality_meeting.json").read_text(encoding="utf-8"))
        order = meta["field_order"]
        self.assertEqual(order[order.index("minutes_section") + 1], "special_requirements")
        field = next(f for f in meta["fields"] if f["fieldname"] == "special_requirements")
        self.assertEqual((field["fieldtype"], field["label"]), ("Small Text", "特殊要求"))
        self.assertEqual([f["fieldname"] for f in meta["fields"]], order)

    def test_highlight_only_after_submit_with_text(self):
        js = (DOCTYPE_DIR / "quality_meeting.js").read_text(encoding="utf-8")
        self.assertIn('toggleClass("qc-meeting-special-highlight", submitted && Boolean(text))', js)
        self.assertIn("highlightSpecial(frm);", js)
        css = (APP / "public/css/quality_meeting.css").read_text(encoding="utf-8")
        self.assertIn(".qc-meeting-special-highlight .control-value", css)

    def test_pdf_shows_special_requirements(self):
        html = (APP / "templates/quality_meeting/pre_production.html").read_text(encoding="utf-8")
        self.assertIn("doc.special_requirements | e", html)
        self.assertLess(html.index("special_requirements | e"), html.index("织片（毛料）"))

    def test_css_cache_bumped(self):
        hooks = (APP / "hooks.py").read_text(encoding="utf-8")
        self.assertIn("quality_meeting.css?v=5", hooks)


if __name__ == "__main__":
    unittest.main()
