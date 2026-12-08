import runpy
import sys
import unittest
from datetime import datetime
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch


CONTROLLER = Path(__file__).resolve().parents[1] / "knitwear_qc/qc_dashboards/doctype/quality_meeting/quality_meeting.py"


class ValidationError(Exception):
    pass


def throw(message):
    raise ValidationError(message)


class Row(SimpleNamespace):
    def update(self, values):
        vars(self).update(values)

    def get(self, key):
        return getattr(self, key, None)


class QualityMeetingWorkflowTests(unittest.TestCase):
    def test_production_manager_position_available(self):
        import json

        path = Path(__file__).resolve().parents[1] / (
            "knitwear_qc/qc_dashboards/doctype/quality_meeting_attendee/quality_meeting_attendee.json"
        )
        meta = json.loads(path.read_text(encoding="utf-8"))
        options = meta["fields"][0]["options"].splitlines()
        self.assertIn("生产经理", options)
        self.assertLess(options.index("QA经理"), options.index("生产经理"))
        self.assertLess(options.index("生产经理"), options.index("前整主管"))

    def test_craft_master_and_sales_positions_available(self):
        import json

        path = Path(__file__).resolve().parents[1] / (
            "knitwear_qc/qc_dashboards/doctype/quality_meeting_attendee/quality_meeting_attendee.json"
        )
        options = json.loads(path.read_text(encoding="utf-8"))["fields"][0]["options"].splitlines()
        self.assertEqual(options[-2:], ["工艺师傅", "业务人员"])
        self.assertEqual(len(options), len(set(options)))

    def setUp(self):
        modules = {
            name: ModuleType(name)
            for name in ("frappe", "frappe.model", "frappe.model.document", "frappe.utils", "frappe.utils.pdf", "PIL")
        }
        frappe = modules["frappe"]
        frappe._ = lambda message: message
        frappe.throw = throw
        frappe.whitelist = lambda **kwargs: lambda fn: fn
        frappe.get_meta = lambda *args: SimpleNamespace(
            get_field=lambda *args: SimpleNamespace(options="QA经理\n前整主管\n后整主管")
        )
        modules["frappe.utils"].format_datetime = str
        modules["frappe.utils"].now_datetime = lambda: None
        modules["frappe.utils"].get_datetime = lambda value: (
            datetime.fromisoformat(value) if isinstance(value, str) else value
        )
        modules["frappe.utils.pdf"].get_pdf = lambda *args: b""
        modules["frappe.model.document"].Document = Row
        modules["PIL"].Image = None
        with patch.dict(sys.modules, modules):
            self.module = runpy.run_path(str(CONTROLLER))

    def meeting(self, attendees, previous=()):
        return self.module["QualityMeeting"](
            meeting_type="产前会议", production_order="TEST-PO", attendees=attendees, flags={},
            get_doc_before_save=lambda: Row(meeting_type="产前会议", production_order="TEST-PO",
                meeting_datetime=datetime(2026, 12, 1, 9), attendees=previous),
        )

    def test_only_existing_legacy_meetings_can_still_save_as_inspections(self):
        guard = self.module["keep_legacy_meetings_in_history"]
        legacy = "产前会 Pre-Production Meeting"
        with self.assertRaisesRegex(ValidationError, "质量会议"):
            guard(Row(record_type=legacy, get_doc_before_save=lambda: None))
        guard(Row(record_type=legacy, get_doc_before_save=lambda: Row(record_type=legacy)))
        guard(Row(record_type="验货 Inspection"))

    def test_submit_requires_all_selected_participants(self):
        signed = Row(position="QA经理", attendee_name="合成签名甲", signature_image="signed", signed_on="2026-12-01 09:00:00")
        pending = Row(position="前整主管", signature_image=None)
        with self.assertRaisesRegex(ValidationError, "请先设置参会人员"):
            self.meeting([]).before_submit()
        with self.assertRaisesRegex(ValidationError, "前整主管"):
            self.meeting([signed, pending]).before_submit()
        self.meeting([signed]).before_submit()

    def test_saving_draft_cannot_add_or_remove_a_signature_outside_the_signing_action(self):
        signed = Row(position="后整主管", attendee_name="合成签名乙", signature_image="signed", signed_on="2026-12-01 09:00:00")
        with self.assertRaisesRegex(ValidationError, "添加签名"):
            self.meeting([signed]).validate()
        with self.assertRaisesRegex(ValidationError, "不能删除或修改"):
            self.meeting([], previous=[signed]).validate()
        self.meeting([signed], previous=[signed]).validate()

    def test_browser_serialized_timestamps_preserve_the_saved_snapshot_and_signature(self):
        saved_at = datetime(2026, 12, 1, 9)
        saved = Row(position="后整主管", attendee_name="合成签名甲", signature_image="signed", signed_on=saved_at)
        payload = Row(**{**vars(saved), "signed_on": saved_at.isoformat()})
        draft = self.meeting([payload], previous=[saved])
        draft.meeting_datetime = "2026-12-01 09:00:00"
        draft.validate()
        self.assertEqual(draft.meeting_datetime, saved_at)

    def test_signature_action_records_a_position_without_a_name(self):
        meeting = self.meeting([Row(position="QA经理", signature_image=None)])
        meeting.docstatus = 0
        meeting.flags = Row()
        meeting.check_permission = lambda permission: self.assertEqual(permission, "write")
        meeting.save = meeting.validate
        signing = self.module["sign_attendee"]
        globals_ = signing.__globals__
        globals_["frappe"].get_doc = lambda doctype, name, **kwargs: meeting
        signed_at = datetime(2026, 12, 1, 9)
        with patch.dict(globals_, {"_clean_signature": lambda value: value, "now_datetime": lambda: signed_at}):
            signing("QMT-TEST", "QA经理", "signed")
        row = meeting.attendees[0]
        self.assertIsNone(row.get("attendee_name"))
        self.assertEqual(row.signature_image, "signed")
        self.assertEqual(row.signed_on, signed_at)
        meeting.before_submit()
