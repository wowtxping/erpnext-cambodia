"""Offline controller regression only: no Frappe lifecycle, database or permissions.

The framework is stubbed solely to call actual controller hooks; it does not
prove Frappe lifecycle, persistence or permission behavior.
"""
import ast
import importlib.util
import json
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

DOCTYPES = Path(__file__).resolve().parents[1] / 'knitwear_shipping' / 'knitwear_shipping' / 'doctype'
EXPECTED = {
    'CDC Permit', 'OPA Permit', 'Shipping Import Document',
    'Shipping Export Document', 'Shipping Allocation',
    'Shipping Weight Confirmation', 'Shipping Permit Usage',
    'Shipping Permit Baseline', 'Shipping Import Invoice',
}


class SubmissionBlocked(Exception):
    pass


def load_controllers():
    """Discover submittable metadata so a new DocType cannot escape coverage."""
    schemas = {}
    controllers = {}
    for path in DOCTYPES.glob('*/*.json'):
        schema = json.loads(path.read_text())
        if not schema.get('is_submittable'):
            continue
        name = schema['name']
        source = path.with_suffix('.py')
        tree = ast.parse(source.read_text())
        # Extract the current policy literal, rather than inventing a company or
        # asserting that the policy is correct. Policy still needs replacement.
        company_values = [node.comparators[0].value for node in ast.walk(tree)
                          if isinstance(node, ast.Compare)
                          and isinstance(node.left, ast.Attribute)
                          and node.left.attr == 'company'
                          and len(node.ops) == 1 and isinstance(node.ops[0], ast.NotEq)
                          and len(node.comparators) == 1
                          and isinstance(node.comparators[0], ast.Constant)
                          and isinstance(node.comparators[0].value, str)]
        if len(company_values) != 1:
            raise AssertionError(f'{name}: company policy changed; review the test and policy')
        spec = importlib.util.spec_from_file_location('_offline_' + path.stem, source)
        if spec is None or spec.loader is None:
            raise AssertionError(f'{name}: controller cannot be loaded')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        schemas[name] = (schema, company_values[0])
        controllers[name] = getattr(module, ''.join(name.split()))
    return schemas, controllers


def synthetic_document(cls, company):
    doc = cls()
    # Compliant-looking synthetic values do not bypass a disabled backend.
    values = {
        'docstatus': 0, 'company': company, 'brand': 'SYNTH-BRAND-A',
        'permit_type': 'CDC Permit', 'permit': 'SYNTH-PERMIT-100',
        'usage_scope': 'CDC Import', 'permit_line_reference': 'SYNTH-LINE-1',
        'source_line_reference': 'SYNTH-SOURCE-1', 'quantity': '60', 'uom': 'Kg',
        'net_weight': '60', 'net_weight_uom': 'Kg', 'weight': '60',
        'weight_uom': 'Kg', 'amount': '20.00', 'currency': 'USD',
        'category': 'YARN', 'direction': 'Export', 'destination_country': 'United States',
        'review_status': 'Approved', 'baseline_status': 'Confirmed',
        'reviewed_by': 'forged-reviewer@example.invalid',
        'reviewed_on': '2026-01-01 00:00:00', 'evidence': '/private/files/synthetic.pdf',
        'owner': 'forged-owner@example.invalid', 'reversal_of': 'SYNTH-OTHER',
        'source_reference': 'SYNTH-UNVERIFIED', 'lines': [
            {'source_reference': 'SYNTH-BENIGN-ONLY', 'quantity': '60'}],
    }
    for key, value in values.items():
        setattr(doc, key, value)
    return doc


class OfflineSubmissionGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        frappe = types.ModuleType('frappe')
        def throw(message, *args, **kwargs):
            raise SubmissionBlocked(message)
        setattr(frappe, 'throw', throw)
        model = types.ModuleType('frappe.model')
        document = types.ModuleType('frappe.model.document')
        setattr(document, 'Document', type('Document', (), {}))
        cls.modules = patch.dict(sys.modules, {'frappe': frappe, 'frappe.model': model,
                                               'frappe.model.document': document})
        cls.modules.start()
        try:
            cls.schemas, cls.controllers = load_controllers()
        except BaseException:
            cls.modules.stop()
            raise

    @classmethod
    def tearDownClass(cls):
        cls.modules.stop()

    def test_submittable_metadata_has_explicit_guard_coverage(self):
        self.assertEqual(set(self.schemas), EXPECTED,
                         'Review every added or removed submittable controller')
        for name, cls in self.controllers.items():
            with self.subTest(doctype=name):
                self.assertTrue(callable(getattr(cls, 'before_submit', None)))
                self.assertTrue(callable(getattr(cls, 'validate', None)))

    def test_guard_rejects_compliant_looking_and_forged_payloads(self):
        for name, cls in self.controllers.items():
            company = self.schemas[name][1]
            for variant in ('apparently_valid', 'forged_review', 'unknown_history',
                            'foreign_source', 'us_partial_provenance', 'reversal',
                            'malformed_dangerous_field'):
                doc = synthetic_document(cls, company)
                if variant == 'apparently_valid':
                    doc.reversal_of = None
                    doc.reviewed_by = doc.reviewed_on = doc.review_status = None
                elif variant == 'unknown_history':
                    doc.baseline_status = 'Unknown'
                    doc.quantity = None
                elif variant == 'foreign_source':
                    doc.permit_line_reference = 'SYNTH-OTHER-PERMIT-LINE'
                elif variant == 'us_partial_provenance':
                    doc.destination_country = 'Canada'
                    doc.lines = [{'source_reference': 'SYNTH-CLIENT-SUBSET'}]
                elif variant == 'reversal':
                    doc.reversal_reason = 'synthetic correction'
                elif variant == 'malformed_dangerous_field':
                    doc.review_status = {'__class__': 'Approved'}
                with self.subTest(doctype=name, variant=variant, hook='before_submit'):
                    with self.assertRaisesRegex(SubmissionBlocked, 'Submission is disabled'):
                        doc.before_submit()
                # Only call on_submit where the actual controller overrides it;
                # inherited Frappe machinery is not present in this offline stub.
                if 'on_submit' in cls.__dict__:
                    with self.subTest(doctype=name, variant=variant, hook='on_submit'):
                        with self.assertRaisesRegex(SubmissionBlocked, 'Submission is disabled'):
                            doc.on_submit()
                for status in (1, '1'):
                    doc.docstatus = status
                    with self.subTest(doctype=name, variant=variant, status=status):
                        with self.assertRaisesRegex(SubmissionBlocked, 'Submission is disabled'):
                            doc.validate()

    def test_two_synthetic_companies_are_denied_in_draft(self):
        for name, cls in self.controllers.items():
            for company in ('SYNTH-COMPANY-A', 'SYNTH-COMPANY-B'):
                doc = synthetic_document(cls, company)
                doc.reviewed_by = doc.reviewed_on = doc.review_status = None
                with self.subTest(doctype=name, company=company):
                    with self.assertRaises(SubmissionBlocked):
                        doc.validate()

    def test_draft_rejects_each_review_marker_even_when_set_alone(self):
        for name, cls in self.controllers.items():
            schema, company = self.schemas[name]
            fields = {field['fieldname']: field for field in schema['fields']}
            markers: dict[str, list[object]] = {
                'reviewed_by': ['forged-reviewer@example.invalid'],
                'reviewed_on': ['2026-01-01 00:00:00'],
            }
            if 'review_status' in fields:
                markers['review_status'] = fields['review_status']['options'].splitlines()[1:] + ['Approved']
            # Reject arbitrary malformed client markers, including on DocTypes
            # where the field is not defined in metadata.
            markers.setdefault('review_status', [])
            for values in markers.values():
                values.append({'__class__': 'Approved'})
            for field, values in markers.items():
                for value in values:
                    doc = synthetic_document(cls, company)
                    doc.reviewed_by = doc.reviewed_on = doc.review_status = None
                    setattr(doc, field, value)
                    with self.subTest(doctype=name, field=field, value=value):
                        with self.assertRaisesRegex(SubmissionBlocked, 'review'):
                            doc.validate()

    def test_baseline_draft_rejects_confirmation_and_unrecognized_statuses(self):
        name = 'Shipping Permit Baseline'
        for status in ('Confirmed', 'Pending', 'unknown', ' Confirmed ', {}, [], 0, False):
            doc = synthetic_document(self.controllers[name], self.schemas[name][1])
            doc.reviewed_by = doc.reviewed_on = doc.review_status = None
            doc.baseline_status = status
            with self.subTest(status=status):
                with self.assertRaisesRegex(SubmissionBlocked, 'baseline status'):
                    doc.validate()

    def test_draft_accepts_empty_markers_and_ordinary_evidence(self):
        for name, cls in self.controllers.items():
            for empty in (None, ''):
                doc = synthetic_document(cls, self.schemas[name][1])
                doc.reviewed_by = doc.reviewed_on = doc.review_status = empty
                doc.baseline_status = 'Unknown'
                doc.review_notes = 'Draft review evidence, not approval'
                with self.subTest(doctype=name, empty=empty):
                    doc.validate()
                    self.assertEqual(doc.evidence, '/private/files/synthetic.pdf')
                    self.assertEqual(doc.review_notes, 'Draft review evidence, not approval')
                    self.assertEqual(doc.baseline_status, 'Unknown')

    def test_baseline_draft_accepts_blank_or_unknown_and_preserves_evidence_and_quantities(self):
        name = 'Shipping Permit Baseline'
        for status in (None, '', 'Unknown'):
            doc = synthetic_document(self.controllers[name], self.schemas[name][1])
            doc.reviewed_by = doc.reviewed_on = doc.review_status = None
            doc.baseline_status = status
            doc.source_attachment = '/private/files/source.pdf'
            doc.validate()
            with self.subTest(status=status):
                self.assertEqual(doc.baseline_status, status)
                self.assertEqual(doc.quantity, '60')
                self.assertEqual(doc.net_weight, '60')
                self.assertEqual(doc.amount, '20.00')
                self.assertEqual(doc.evidence, '/private/files/synthetic.pdf')
                self.assertEqual(doc.source_attachment, '/private/files/source.pdf')


if __name__ == '__main__':
    unittest.main()
