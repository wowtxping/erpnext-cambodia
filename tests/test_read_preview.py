"""Synthetic mocks only: no actual Frappe installation or ACL is tested."""
import importlib
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, create_autospec, patch


def frappe_has_permission(doctype=None, ptype="read", doc=None, user=None, throw=False, *,
                          parent_doctype=None, debug=False, ignore_share_permissions=False):
    """Signature of the public Frappe 16.55.2 wrapper."""

APP = str(Path(__file__).resolve().parents[1] / "apps" / "knitwear_shipping")
if APP not in sys.path:
    sys.path.insert(0, APP)

COMPANY = "EXAMPLE KNITWEAR CO., LTD."


class PreviewTests(unittest.TestCase):
    def setUp(self):
        self.frappe = types.ModuleType("frappe")
        self.frappe.session = types.SimpleNamespace(user="reader@example.test")
        self.frappe.has_permission = create_autospec(frappe_has_permission, return_value=True)
        self.doc = types.SimpleNamespace(doctype="CDC Permit", name="permit-1", company=COMPANY,
            source_attachment="/private/files/secret", lines=[{"private": "x"}], permit_number="sensitive")
        self.frappe.get_doc = Mock(return_value=self.doc)
        self.patch = patch.dict(sys.modules, {"frappe": self.frappe})
        self.patch.start()
        self.addCleanup(self.patch.stop)
        sys.modules.pop("knitwear_shipping.services.read_preview", None)
        try:
            self.service = importlib.import_module("knitwear_shipping.services.read_preview")
        except ModuleNotFoundError as exc:
            self.fail(f"internal preview module missing: {exc}")

    def test_cdc_and_opa_return_only_identifier_metadata(self):
        for doctype in ("CDC Permit", "OPA Permit"):
            with self.subTest(doctype=doctype):
                self.doc.doctype = doctype
                self.frappe.has_permission.reset_mock()
                self.frappe.get_doc.reset_mock()
                self.assertEqual(self.service.read_preview(doctype, "permit-1"),
                                 {"doctype": doctype, "name": "permit-1"})
                self.frappe.get_doc.assert_called_once_with(doctype, "permit-1")
                calls = self.frappe.has_permission.call_args_list
                self.assertEqual(calls[0].args, (doctype,))
                self.assertEqual(calls[0].kwargs["doc"], "permit-1")
                self.assertEqual(calls[1].args, ("Company",))
                self.assertEqual(calls[1].kwargs["doc"], COMPANY)
                self.assertEqual(calls[2].kwargs["doc"], self.doc)
                for call in calls:
                    self.assertEqual(call.kwargs["ptype"], "read")
                    self.assertEqual(call.kwargs["user"], "reader@example.test")

    def test_guest_and_missing_session_rejected_before_read(self):
        for user in ("Guest", "", None):
            with self.subTest(user=user):
                self.frappe.session.user = user
                with self.assertRaises(PermissionError):
                    self.service.read_preview("CDC Permit", "permit-1")
                self.frappe.has_permission.assert_not_called()
                self.frappe.get_doc.assert_not_called()
        del self.frappe.session
        with self.assertRaises(PermissionError):
            self.service.read_preview("CDC Permit", "permit-1")

    def test_rejects_other_types_and_invalid_names_before_read(self):
        for doctype, name in [("Company", "permit-1"), ("CDC Permit", ""),
                              ("CDC Permit", None), ("CDC Permit", ["permit-1"])]:
            with self.subTest(doctype=doctype, name=name):
                with self.assertRaises((ValueError, PermissionError)):
                    self.service.read_preview(doctype, name)
                self.frappe.has_permission.assert_not_called()
                self.frappe.get_doc.assert_not_called()

    def test_non_plain_input_strings_are_rejected_before_permission_checks(self):
        class PretendString(str):
            pass

        class EqualToEverything:
            def __eq__(self, other):
                raise AssertionError("must not compare untrusted object")

        for field, value in (("doctype", PretendString("CDC Permit")),
                             ("doctype", EqualToEverything()),
                             ("name", PretendString("permit-1")),
                             ("user", PretendString("reader@example.test"))):
            with self.subTest(field=field, value=type(value).__name__):
                self.frappe.session.user = value if field == "user" else "reader@example.test"
                with self.assertRaises((ValueError, PermissionError)):
                    self.service.read_preview(value if field == "doctype" else "CDC Permit",
                                              value if field == "name" else "permit-1")
                self.frappe.has_permission.assert_not_called()
                self.frappe.get_doc.assert_not_called()

    def test_denied_document_or_company_never_loads_document(self):
        for grants in ([False], [True, False]):
            with self.subTest(grants=grants):
                self.frappe.has_permission.reset_mock()
                self.frappe.has_permission.side_effect = grants
                with self.assertRaises(PermissionError):
                    self.service.read_preview("CDC Permit", "permit-1")
                self.frappe.get_doc.assert_not_called()

    def test_loaded_document_permission_is_rechecked(self):
        self.frappe.has_permission.side_effect = [True, True, False]
        with self.assertRaises(PermissionError):
            self.service.read_preview("CDC Permit", "permit-1")
        self.frappe.get_doc.assert_called_once()

    def test_mismatched_company_or_document_identity_is_rejected(self):
        for field, value in [("company", "CX"), ("company", "Other Company"),
                             ("company", None), ("name", "other"), ("doctype", "OPA Permit")]:
            with self.subTest(field=field, value=value):
                before = getattr(self.doc, field)
                setattr(self.doc, field, value)
                with self.assertRaises(PermissionError):
                    self.service.read_preview("CDC Permit", "permit-1")
                setattr(self.doc, field, before)

    def test_non_plain_document_fields_fail_without_comparison(self):
        class EqualToEverything:
            compared = False

            def __eq__(self, other):
                self.compared = True
                raise AssertionError("must not compare untrusted object")

            def __ne__(self, other):
                self.compared = True
                raise AssertionError("must not compare untrusted object")

        class PretendString(str):
            pass

        for field, expected in (("doctype", "CDC Permit"), ("name", "permit-1"),
                                ("company", COMPANY)):
            for value in (PretendString(expected), EqualToEverything()):
                with self.subTest(field=field, value=type(value).__name__):
                    self.doc.doctype, self.doc.name, self.doc.company = "CDC Permit", "permit-1", COMPANY
                    setattr(self.doc, field, value)
                    self.frappe.has_permission.reset_mock()
                    with self.assertRaisesRegex(PermissionError, "^Permit preview not permitted$"):
                        self.service.read_preview("CDC Permit", "permit-1")
                    self.assertEqual(self.frappe.has_permission.call_count, 2)
                    if isinstance(value, EqualToEverything):
                        self.assertFalse(value.compared)
                    setattr(self.doc, field, expected)

    def test_permission_and_load_exceptions_are_uniform_and_do_not_leak(self):
        for failing_step in ("first_permission", "company_permission", "get_doc", "document_permission"):
            with self.subTest(step=failing_step):
                self.frappe.has_permission.reset_mock()
                self.frappe.has_permission.side_effect = None
                self.frappe.get_doc.reset_mock(side_effect=True)
                secret = RuntimeError("secret internal identity and details")
                if failing_step == "get_doc":
                    self.frappe.get_doc.side_effect = secret
                else:
                    grants = {"first_permission": [secret], "company_permission": [True, secret],
                              "document_permission": [True, True, secret]}
                    self.frappe.has_permission.side_effect = grants[failing_step]
                with self.assertRaisesRegex(PermissionError, "^Permit preview not permitted$") as caught:
                    self.service.read_preview("CDC Permit", "permit-1")
                self.assertTrue(caught.exception.__suppress_context__)
                if failing_step in ("first_permission", "company_permission"):
                    self.frappe.get_doc.assert_not_called()


if __name__ == "__main__":
    unittest.main()
