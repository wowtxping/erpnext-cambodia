import sys
import unittest
from dataclasses import FrozenInstanceError, replace
from decimal import Decimal as D, localcontext, Inexact, Rounded
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'apps' / 'knitwear_shipping'))
from knitwear_shipping import domain as d


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.p = d.Permit('p', 'YARN', 'KG', D('10'))
        self.baseline = d.Baseline('b', 'p', D('0'), 'alice', '2026-01-01T00:00:00Z', 'record')
        self.i1 = d.ImportReceipt('i1', 'p', 'A', D('6'), D('6'), D('12'), 'USD')
        self.i2 = d.ImportReceipt('i2', 'p', 'B', D('4'), D('4'), D('8'), 'EUR')

    def test_imports_consume_shared_quota_without_export(self):
        ledger = (self.baseline, self.i1, self.i2)
        result = d.reconcile_imports(ledger, (self.p,))
        self.assertEqual(result.remaining['p'], D('0'))
        self.assertEqual(result.by_brand[('p', 'A', 'USD')], (D('6'), D('6'), D('12')))
        with self.assertRaises(ValueError):
            d.reconcile_imports(ledger + (replace(self.i2, id='i3', quantity=D('1')),), (self.p,))

    def test_unknown_baseline_and_explicit_zero(self):
        self.assertIsNone(d.reconcile_imports((self.i1,), (self.p,)).remaining['p'])
        self.assertEqual(d.reconcile_imports((self.i1, self.baseline), (self.p,)).remaining['p'], D('4'))
        for b in (replace(self.baseline, confirmer=''), replace(self.baseline, evidence=''),
                  replace(self.baseline, confirmed_at='bad'), replace(self.baseline, used=D('5'))):
            with self.subTest(b=b), self.assertRaises(ValueError):
                d.reconcile_imports((self.i1, b), (self.p,))

    def test_receipt_reversal_and_prefix_validation(self):
        rev = d.LedgerReversal('r', 'i1', 'alice', '2026-01-02T00:00:00Z', 'correction')
        ledger = (self.baseline, self.i1, rev)
        self.assertEqual(d.reconcile_imports(ledger, (self.p,)).remaining['p'], D('10'))
        self.assertEqual(d.reconcile_imports(ledger, (self.p,)).by_brand, {})
        for extra in (replace(rev, id='r2'), replace(self.i1)):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                d.reconcile_imports(ledger + (extra,), (self.p,))
        with self.assertRaises(ValueError):
            d.reconcile_imports((self.baseline, self.i1, replace(self.i2, quantity=D('5')), rev), (self.p,))
        with self.assertRaises(FrozenInstanceError):
            self.i1.quantity = D('1')

    def test_baseline_reversal_makes_balance_unknown_until_new_confirmation(self):
        rev = d.LedgerReversal('r', 'b', 'alice', '2026-01-02T00:00:00Z', 'wrong opening')
        ledger = (self.baseline, self.i1, rev)
        self.assertIsNone(d.reconcile_imports(ledger, (self.p,)).remaining['p'])
        corrected = replace(self.baseline, id='b2', used=D('2'))
        self.assertEqual(d.reconcile_imports(ledger + (corrected,), (self.p,)).remaining['p'], D('2'))
        opening = d.WeightBaseline('w', 'A', 'YARN', D('10'), 'alice', '2026-01-01T00:00:00Z', 'sheet')
        use = d.WeightUse('u', 'A', 'YARN', D('2'), 'alice', '2026-01-02T00:00:00Z', 'sheet')
        reversal = replace(rev, target_id='w')
        self.assertIsNone(d.reconcile_weights((opening, use, reversal))[('A', 'YARN')])

    def test_import_validation_and_currency_isolation(self):
        for receipt in (replace(self.i1, quantity=1.0), replace(self.i1, quantity=D('NaN')),
                        replace(self.i1, amount=D('-1')), replace(self.i1, currency='XYZ'),
                        replace(self.i1, permit_id='missing')):
            with self.subTest(receipt=receipt), self.assertRaises(ValueError):
                d.reconcile_imports((receipt,), (self.p,))
        result = d.reconcile_imports((self.baseline, self.i1, replace(self.i2, brand='A')), (self.p,))
        self.assertEqual(len(result.by_brand), 2)

    def test_manual_brand_category_weight_balance_without_lot_allocation(self):
        baseline = d.WeightBaseline('w0', 'A', 'YARN', D('10'), 'alice', '2026-01-01T00:00:00Z', 'stocktake')
        balance = d.WeightUse('w1', 'A', 'YARN', D('3.5'), 'bob', '2026-01-02T00:00:00Z', 'worksheet')
        rows = d.reconcile_weights((baseline, balance))
        self.assertEqual(rows[('A', 'YARN')], D('6.5'))
        self.assertIsNone(d.reconcile_weights((balance,))[('A', 'YARN')])
        for bad in (replace(balance, net_kg=D('11')), replace(balance, evidence=''),
                    replace(balance, net_kg=1.5), replace(balance, category='UNKNOWN')):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                d.reconcile_weights((baseline, bad))
        rev = d.LedgerReversal('r', 'w1', 'bob', '2026-01-03T00:00:00Z', 'correction')
        self.assertEqual(d.reconcile_weights((baseline, balance, rev))[('A', 'YARN')], D('10'))
        with self.assertRaises(ValueError):
            d.reconcile_weights((baseline, balance, rev, replace(rev, id='r2')))

    def test_opa_export_permit_is_distinct_and_destination_fail_closed(self):
        p = d.OpaExportPermit('ex-p', D('10'))
        event = d.OpaExport('e', 'ex-p', 'GB', D('7'), ('OPA PANELS',))
        result = d.reconcile_opa_exports((event,), (p,))
        self.assertIsNone(result['ex-p'])
        for bad in (replace(event, destination='USA'), replace(event, destination='Canada'),
                    replace(event, materials=()), replace(event, materials=('UNKNOWN',)),
                    replace(event, finished_pcs=D('1.5')), replace(event, permit_id='missing')):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                d.reconcile_opa_exports((bad,), (p,))
        with self.assertRaises(ValueError):
            d.reconcile_opa_exports((event, replace(event, id='e2', finished_pcs=D('4'))), (p,))
        rev = d.LedgerReversal('r', 'e', 'alice', '2026-01-02T00:00:00Z', 'cancel')
        self.assertIsNone(d.reconcile_opa_exports((event, rev), (p,))['ex-p'])

    def test_general_export_provenance_gate_and_classification(self):
        d.validate_export('US', ['YARN'])
        d.validate_export('GB', ['OPA PANELS'])
        for country, materials in [('US', ['OPA PANELS']), ('CA', ['OPA PANELS']),
                                   ('GB', []), ('Canada', [None]), ('ZZ', ['YARN'])]:
            with self.subTest(country=country, materials=materials), self.assertRaises(ValueError):
                d.validate_export(country, materials)
        self.assertEqual(d.classify_export({'cashmere': D('100')}), 'CASHMERE YARN')
        self.assertEqual(d.classify_export({'cashmere': D('80'), 'wool': D('20')}), 'YARN')
        for value in (None, {}, {'cashmere': D('99')}, {'cashmere': D('80'), 'unknown': D('20')}):
            self.assertEqual(d.classify_export(value), 'unknown')

    def test_exact_arithmetic_ignores_caller_decimal_context(self):
        tiny = D('1e-28')
        over = replace(self.i2, id='tiny', quantity=tiny)
        with localcontext() as ctx:
            ctx.prec = 3
            ctx.traps[Inexact] = True
            ctx.traps[Rounded] = True
            with self.assertRaises(ValueError):
                d.reconcile_imports((self.baseline, replace(self.i1, quantity=D('10')), over), (self.p,))
            self.assertEqual(d.classify_export({'cashmere': D('100'), 'wool': tiny}), 'unknown')
            opening = d.WeightBaseline('w', 'A', 'YARN', D('10'), 'alice', '2026-01-01T00:00:00Z', 'record')
            use = d.WeightUse('u', 'A', 'YARN', D('10.0000000000000000000000000001'), 'alice', '2026-01-01T00:00:00Z', 'record')
            with self.assertRaises(ValueError):
                d.reconcile_weights((opening, use))
            p = d.OpaExportPermit('opa', D('1000'))
            e = d.OpaExport('e', 'opa', 'GB', D('1000'), ('OPA PANELS',))
            with self.assertRaises(ValueError):
                d.reconcile_opa_exports((e, replace(e, id='extra', finished_pcs=D('1'))), (p,))

    def test_numeric_subclasses_and_spoofs_rejected_across_ledgers(self):
        class DecimalSubclass(D):
            def is_finite(self):
                raise AssertionError('subclass methods must not run')

        class DecimalSpoof:
            def __getattribute__(self, name):
                if name == '__class__':
                    return D
                return object.__getattribute__(self, name)

        weight = d.WeightBaseline('w', 'A', 'YARN', D('1'), 'alice', '2026-01-01T00:00:00Z', 'record')
        inflow = d.WeightInflow('i', 'A', 'YARN', D('1'), 'alice', '2026-01-01T00:00:00Z', 'record')
        use = d.WeightUse('u', 'A', 'YARN', D('1'), 'alice', '2026-01-01T00:00:00Z', 'record')
        opa_p = d.OpaExportPermit('opa', D('10'))
        opa_b = d.OpaExportBaseline('ob', 'opa', D('1'), 'alice', '2026-01-01T00:00:00Z', 'record')
        opa_e = d.OpaExport('oe', 'opa', 'GB', D('1'), ('OPA PANELS',))
        for value in (DecimalSubclass('1'), DecimalSpoof(), 1, True, 1.0):
            cases = (
                lambda: d.reconcile_imports((), (replace(self.p, approved_quantity=value),)),
                lambda: d.reconcile_imports((replace(self.baseline, used=value),), (self.p,)),
                *(lambda field=field: d.reconcile_imports((replace(self.i1, **{field: value}),), (self.p,))
                  for field in ('quantity', 'net_kg', 'amount')),
                *(lambda event=event: d.reconcile_weights((replace(event, net_kg=value),))
                  for event in (weight, inflow, use)),
                lambda: d.reconcile_opa_exports((), (replace(opa_p, approved_pcs=value),)),
                lambda: d.reconcile_opa_exports((replace(opa_b, used_pcs=value),), (opa_p,)),
                lambda: d.reconcile_opa_exports((replace(opa_e, finished_pcs=value),), (opa_p,)),
            )
            for index, case in enumerate(cases):
                with self.subTest(value=type(value).__name__, case=index), self.assertRaisesRegex(ValueError, 'expected finite nonnegative Decimal'):
                    case()

    def test_classification_converts_exact_supported_values_without_float(self):
        class DecimalSubclass(D):
            def __radd__(self, other):
                raise AssertionError('classification must convert before arithmetic')

        self.assertEqual(d.classify_export({'cashmere': DecimalSubclass('100')}), 'CASHMERE YARN')
        self.assertEqual(d.classify_export({'cashmere': '80', 'wool': 20}), 'YARN')
        for value in (100.0, True, D('NaN'), D('Infinity')):
            with self.subTest(value=value):
                self.assertEqual(d.classify_export({'cashmere': value}), 'unknown')

    def test_pathological_decimal_inputs_are_rejected(self):
        for value in (D('1e-1000000'), D('1e1000000'), D('1' * 1000)):
            with self.subTest(value=value), self.assertRaises(ValueError):
                d.reconcile_imports((replace(self.i1, quantity=value),), (self.p,))
            self.assertEqual(d.classify_export({'cashmere': value}), 'unknown')

    def test_opa_unknown_historical_usage_and_confirmed_baseline(self):
        p = d.OpaExportPermit('opa', D('10'))
        e = d.OpaExport('e', 'opa', 'GB', D('3'), ('OPA PANELS',))
        self.assertIsNone(d.reconcile_opa_exports((e,), (p,))['opa'])
        b = d.OpaExportBaseline('b', 'opa', D('2'), 'alice', '2026-01-01T00:00:00Z', 'record')
        self.assertEqual(d.reconcile_opa_exports((b, e), (p,))['opa'], D('5'))
        with self.assertRaises(ValueError):
            d.reconcile_opa_exports((replace(b, evidence=''), e), (p,))
        with self.assertRaises(ValueError):
            d.reconcile_opa_exports((replace(b, used_pcs=D('8')), e), (p,))
        rev = d.LedgerReversal('r', 'b', 'alice', '2026-01-02T00:00:00Z', 'correction')
        self.assertIsNone(d.reconcile_opa_exports((b, e, rev), (p,))['opa'])


    def test_opa_baseline_zero_reconfirmation_and_isolation(self):
        p = d.OpaExportPermit('opa', D('10'))
        other = d.OpaExportPermit('other', D('20'))
        b = d.OpaExportBaseline('b', 'opa', D('0'), 'alice', '2026-01-01T00:00:00Z', 'record')
        e = d.OpaExport('e', 'opa', 'GB', D('3'), ('OPA PANELS',))
        rev = d.LedgerReversal('r', 'b', 'alice', '2026-01-02T00:00:00Z', 'correction')
        self.assertEqual(d.reconcile_opa_exports((e, b), (p, other)), {'opa': D('7'), 'other': None})
        self.assertEqual(d.reconcile_opa_exports((b, e, rev, replace(b, id='b2', used_pcs=D('2'))), (p,))['opa'], D('5'))
        for bad in (replace(b, used_pcs=D('0.5')), replace(b, permit_id='other'), replace(b, confirmer='')):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                d.reconcile_opa_exports((bad,), (p,))
        with self.assertRaises(ValueError):
            d.reconcile_opa_exports((b, replace(b, id='b2')), (p,))

    def test_exact_totals_and_classification_with_hostile_context(self):
        with localcontext() as ctx:
            ctx.prec = 2
            ctx.Emax = 2
            ctx.Emin = -2
            ctx.traps[Inexact] = True
            ctx.traps[Rounded] = True
            result = d.reconcile_imports((self.baseline, replace(self.i1, quantity=D('0.001'), amount=D('1000.01'))), (self.p,))
            self.assertEqual(result.remaining['p'], D('9.999'))
            self.assertEqual(result.by_brand[('p', 'A', 'USD')][2], D('1000.01'))
            self.assertEqual(d.classify_export({'cashmere': D('99.999'), 'wool': D('0.001')}), 'YARN')

    def test_manual_weight_inflows_and_outflows_are_independent(self):
        self.assertTrue(hasattr(d, 'WeightInflow'), 'manual confirmed inflow event is required')
        b = d.WeightBaseline('b', 'A', 'YARN', D('2.00000000000000000001'), 'a', '2026-01-01T00:00:00Z', 'opening')
        i = d.WeightInflow('i', 'A', 'YARN', D('3.25'), 'b', '2026-01-02T00:00:00Z', 'import record')
        j = replace(i, id='j', net_kg=D('4.75'))
        u = d.WeightUse('u', 'A', 'YARN', D('6'), 'c', '2026-01-03T00:00:00Z', 'export record')
        v = replace(u, id='v', net_kg=D('1'))
        rev = d.LedgerReversal('r', 'i', 'd', '2026-01-04T00:00:00Z', 'correction')
        self.assertEqual(d.reconcile_weights((b, i, j, u, v))[('A', 'YARN')], D('3.00000000000000000001'))
        self.assertEqual(d.reconcile_weights((b, i, j, u, rev))[('A', 'YARN')], D('0.75000000000000000001'))
        self.assertIsNone(d.reconcile_weights((i, u))[('A', 'YARN')])
        for bad in (replace(i, evidence=''), replace(i, confirmer=''), replace(i, confirmed_at='2026-01-01'), replace(i, net_kg=D('0'))):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                d.reconcile_weights((b, bad))
        with self.assertRaises(ValueError):
            d.reconcile_weights((b, i, u, rev))
        with self.assertRaises(ValueError):
            d.reconcile_weights((b, self.i1))

    def test_incomplete_fibre_labels_are_unknown(self):
        for label in ('unknown fiber', 'TBD', 'unidentified', 'mystery fibre'):
            with self.subTest(label=label):
                self.assertEqual(d.classify_export({'cashmere': D('80'), label: D('20')}), 'unknown')
                self.assertEqual(d.classify_export({label: D('100')}), 'unknown')
        for label in ('polyamide', 'viscose', 'polyester', 'elastane'):
            self.assertEqual(d.classify_export({'cashmere': D('80'), label: D('20')}), 'YARN')

    def test_import_piece_and_panel_quantities_are_whole(self):
        for category, unit, panel in [('MACHINERY', 'PCS', None), ('OPA PANELS', 'PANELS', 'knit')]:
            p = d.Permit('p', category, unit, D('10'), panel)
            for bad_p, ledger in [
                (replace(p, approved_quantity=D('10.5')), ()),
                (p, (replace(self.baseline, used=D('0.5')),)),
                (p, (replace(self.i1, quantity=D('0.5')),)),
            ]:
                with self.subTest(unit=unit, ledger=ledger), self.assertRaises(ValueError):
                    d.reconcile_imports(ledger, (bad_p,))
            self.assertEqual(d.reconcile_imports((replace(self.baseline, used=D('1.00')),), (p,)).remaining['p'], D('9'))
        self.assertEqual(d.reconcile_imports((replace(self.baseline, used=D('0.5')),), (self.p,)).remaining['p'], D('9.5'))

    def test_unhashable_membership_fields_fail_with_value_error(self):
        weight = d.WeightUse('w', 'A', 'YARN', D('1'), 'alice', '2026-01-01T00:00:00Z', 'record')
        reversal = d.LedgerReversal('r', 'missing', 'alice', '2026-01-01T00:00:00Z', 'record')
        opa = d.OpaExportPermit('opa', D('10'))
        for bad in ([], {}):
            cases = (
                lambda: d.reconcile_imports((), (replace(self.p, category=bad),)),
                lambda: d.reconcile_imports((), (replace(self.p, unit=bad),)),
                lambda: d.reconcile_imports((replace(self.i1, currency=bad),), (self.p,)),
                lambda: d.reconcile_weights((replace(weight, category=bad),)),
                lambda: d.reconcile_imports((replace(reversal, target_id=bad),), (self.p,)),
                lambda: d.reconcile_weights((replace(reversal, target_id=bad),)),
                lambda: d.reconcile_opa_exports((replace(reversal, target_id=bad),), (opa,)),
            )
            for case in cases:
                with self.subTest(bad=bad, case=case), self.assertRaises(ValueError):
                    case()

    def test_weight_brand_separation_and_unknown_history(self):
        b = d.WeightBaseline('b', 'A', 'YARN', D('2'), 'alice', '2026-01-01T00:00:00Z', 'record')
        use = d.WeightUse('u', 'B', 'YARN', D('10'), 'alice', '2026-01-01T00:00:00Z', 'record')
        self.assertEqual(d.reconcile_weights((b, use)), {('A', 'YARN'): D('2'), ('B', 'YARN'): None})


if __name__ == '__main__':
    unittest.main()
