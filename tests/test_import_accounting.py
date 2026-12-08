import sys
import unittest
from decimal import Decimal as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'apps' / 'knitwear_shipping'))


class ImportAccountingTests(unittest.TestCase):
    def test_multiple_declarations_count_invoice_once(self):
        from knitwear_shipping.knitwear_shipping.doctype.shipping_import_document.import_accounting import Invoice, Declaration, preview
        result = preview([Invoice('I1', 'USD', D('100.10'))], [
            Declaration('D1', 'I1', 'USD', D('30.05')),
            Declaration('D2', 'I1', 'USD', D('60.01')),
        ])
        self.assertEqual(result['I1'].invoice_total, D('100.10'))
        self.assertEqual(result['I1'].declaration_total, D('90.06'))
        self.assertEqual(result['I1'].difference, D('10.04'))

    def test_missing_values_remain_unknown(self):
        from knitwear_shipping.knitwear_shipping.doctype.shipping_import_document.import_accounting import Invoice, Declaration, preview
        self.assertIsNone(preview([Invoice('I', 'USD', D('5'))], [])['I'].declaration_total)
        r = preview([Invoice('I', 'USD', None)], [Declaration('D', 'I', 'USD', D('0'))])['I']
        self.assertEqual(r.declaration_total, D('0'))
        self.assertIsNone(r.invoice_total)
        self.assertIsNone(r.difference)
        r = preview([Invoice('I', 'USD', D('5'))], [Declaration('D', 'I', 'USD', None)])['I']
        self.assertIsNone(r.declaration_total)
        self.assertIsNone(r.difference)
        r = preview([Invoice('I', None, D('5'))], [Declaration('D', 'I', 'USD', D('1'))])['I']
        self.assertIsNone(r.difference)

    def test_reject_invalid_or_ambiguous_inputs(self):
        from knitwear_shipping.knitwear_shipping.doctype.shipping_import_document.import_accounting import Invoice, Declaration, preview
        good = Invoice('I', 'USD', D('5'))
        decl = Declaration('D', 'I', 'USD', D('1'))
        cases = [([good, good], []), ([good], [decl, decl]),
                 ([good], [Declaration('D', 'missing', 'USD', D('1'))]),
                 ([good], [Declaration('D', '', 'USD', D('1'))]),
                 ([good], [Declaration('D', 'I', 'EUR', D('1'))]),
                 ([Invoice('I', 'usd', D('5'))], []),
                 ([Invoice('I', 'XYZ', D('5'))], []),
                 ([Invoice('', 'USD', D('5'))], []),
                 ([Invoice('I', 'USD', D('-1'))], []),
                 ([Invoice('I', 'USD', D('NaN'))], []),
                 ([Invoice('I', 'USD', 1.0)], []),
                 ([good], [Declaration('D', 'I', 'USD', D('-1'))])]
        for invoices, declarations in cases:
            with self.subTest(invoices=invoices, declarations=declarations), self.assertRaises(ValueError):
                preview(invoices, declarations)

    def test_decimal_arithmetic_ignores_caller_context(self):
        from decimal import localcontext, Inexact, Rounded
        from knitwear_shipping.knitwear_shipping.doctype.shipping_import_document.import_accounting import Invoice, Declaration, preview
        with localcontext() as ctx:
            ctx.prec = 3
            ctx.traps[Inexact] = ctx.traps[Rounded] = True
            r = preview([Invoice('I', 'USD', D('100'))], [Declaration('D', 'I', 'USD', D('0.0000000000000000000000000001'))])['I']
            self.assertEqual(r.difference, D('99.9999999999999999999999999999'))

    def test_schema_distinguishes_invoice_and_declaration_amounts(self):
        import json
        root = Path(__file__).resolve().parents[1] / 'apps/knitwear_shipping/knitwear_shipping/knitwear_shipping/doctype'
        def fields(slug):
            doc = json.loads((root / slug / (slug + '.json')).read_text())
            return {field['fieldname']: field for field in doc['fields']}
        invoice = fields('shipping_import_invoice')
        declaration = fields('shipping_import_document')
        self.assertEqual(invoice['commercial_total']['fieldtype'], 'Currency')
        self.assertEqual(invoice['commercial_total_known']['fieldtype'], 'Check')
        self.assertEqual(invoice['currency']['options'], 'Currency')
        self.assertEqual(declaration['invoice']['options'], 'Shipping Import Invoice')
        self.assertEqual(declaration['declaration_amount']['fieldtype'], 'Currency')
        self.assertEqual(declaration['declaration_amount_known']['fieldtype'], 'Check')
        self.assertEqual(declaration['declaration_currency']['options'], 'Currency')

    def test_invoice_controller_blocks_submission_and_review_markers(self):
        import importlib.util
        import types
        root = Path(__file__).resolve().parents[1] / 'apps/knitwear_shipping/knitwear_shipping/knitwear_shipping/doctype/shipping_import_invoice/shipping_import_invoice.py'
        class Blocked(Exception): pass
        frappe = types.ModuleType('frappe')
        def throw(msg): raise Blocked(msg)
        frappe.throw = throw
        model = types.ModuleType('frappe.model')
        document = types.ModuleType('frappe.model.document')
        document.Document = type('Document', (), {})
        names = ('frappe', 'frappe.model', 'frappe.model.document')
        old = {n: sys.modules.get(n) for n in names}
        sys.modules.update(dict(zip(names, (frappe, model, document))))
        try:
            spec = importlib.util.spec_from_file_location('invoice_controller_test', root)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            obj = module.ShippingImportInvoice()
            obj.docstatus = 0
            obj.company = None
            obj.validate()
            for method in (obj.before_submit, obj.on_submit):
                with self.assertRaises(Blocked): method()
            obj.docstatus = 1
            with self.assertRaises(Blocked): obj.validate()
            obj.docstatus = 0
            obj.review_status = 'Reviewed'
            with self.assertRaises(Blocked): obj.validate()
            obj.review_status = None
            obj.company = 'Other Company'
            with self.assertRaises(Blocked): obj.validate()
        finally:
            for n, value in old.items():
                if value is None: sys.modules.pop(n, None)
                else: sys.modules[n] = value

    def test_declarations_are_independent_of_commercial_total(self):
        from knitwear_shipping.knitwear_shipping.doctype.shipping_import_document.import_accounting import Invoice, Declaration, preview
        invoice = Invoice('mixed-shipment-invoice', 'USD', D('2'))
        declarations = [Declaration('yarn', invoice.id, 'USD', D('1')),
                        Declaration('accessories', invoice.id, 'USD', D('2')),
                        Declaration('opa-panels', invoice.id, 'USD', D('3'))]
        r = preview(iter([invoice]), iter(declarations))[invoice.id]
        self.assertEqual((r.invoice_total, r.declaration_total, r.difference), (D('2'), D('6'), D('-4')))

    def test_missing_declaration_currency_and_mixed_currencies(self):
        from knitwear_shipping.knitwear_shipping.doctype.shipping_import_document.import_accounting import Invoice, Declaration, preview
        invoice = Invoice('I', None, D('5'))
        self.assertIsNone(preview([invoice], [Declaration('D', 'I', None, D('1'))])['I'].declaration_total)
        with self.assertRaises(ValueError):
            preview([invoice], [Declaration('D1', 'I', 'USD', D('1')), Declaration('D2', 'I', 'EUR', D('1'))])

    def test_absurd_precision_is_rejected_even_without_declarations(self):
        from knitwear_shipping.knitwear_shipping.doctype.shipping_import_document.import_accounting import Invoice, preview
        with self.assertRaises(ValueError):
            preview([Invoice('I', 'USD', D('1e10001'))], [])
