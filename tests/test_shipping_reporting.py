import sys
import unittest
from decimal import Decimal as D, localcontext, Inexact, Rounded
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'apps' / 'knitwear_shipping'))
from knitwear_shipping import domain as d
from knitwear_shipping.domain import reporting


class ReportingTests(unittest.TestCase):
    def test_shared_import_quota_has_one_balance_and_brand_consumption(self):
        permit = d.Permit('p', 'YARN', 'KG', D('10'))
        baseline = d.Baseline('b', 'p', D('2'), 'a', '2026-01-01T00:00:00Z', 'sheet')
        a = d.ImportReceipt('a', 'p', 'A', D('3'), D('3'), D('6'), 'USD')
        b = d.ImportReceipt('c', 'p', 'B', D('1'), D('1'), D('4'), 'EUR')
        result = reporting.preview((permit,), (baseline, a, b), (), (), ())
        row = result['imports']['p']
        self.assertEqual(row['approved'], D('10'))
        self.assertEqual(row['baseline'], D('2'))
        self.assertEqual(row['remaining'], D('4'))
        self.assertEqual(row['consumed'], D('4'))
        self.assertEqual(row['brands']['A']['quantity'], D('3'))
        self.assertEqual(row['brands']['B']['amounts'], {'EUR': D('4')})
        self.assertNotIn('remaining', row['brands']['A'])

    def test_opa_export_and_manual_weight_are_separate_and_unknown_is_not_zero(self):
        imp = d.Permit('panels', 'OPA PANELS', 'PANELS', D('20'), 'knit')
        receipt = d.ImportReceipt('i', 'panels', 'A', D('5'), D('2'), D('7'), 'USD')
        permit = d.OpaExportPermit('export', D('10'))
        event = d.OpaExport('e', 'export', 'GB', D('3'), ('OPA PANELS',))
        inflow = d.WeightInflow('w', 'A', 'YARN', D('2.25'), 'a', '2026-01-01T00:00:00Z', 'sheet')
        result = reporting.preview((imp,), (receipt,), (inflow,), (permit,), (event,))
        self.assertEqual(result['imports']['panels']['unit'], 'PANELS')
        self.assertIsNone(result['imports']['panels']['baseline'])
        self.assertIsNone(result['imports']['panels']['remaining'])
        self.assertEqual(result['opa_exports']['export']['unit'], 'PCS')
        self.assertEqual(result['opa_exports']['export']['approved'], D('10'))
        self.assertEqual(result['opa_exports']['export']['consumed'], D('3'))
        self.assertIsNone(result['opa_exports']['export']['remaining'])
        self.assertIsNone(result['weights'][('A', 'YARN')]['remaining_kg'])
        self.assertEqual(result['weights'][('A', 'YARN')]['inflow_kg'], D('2.25'))

    def test_reversals_reconfirmation_and_currency_totals(self):
        t = '2026-01-01T00:00:00Z'
        p = d.Permit('p', 'YARN', 'KG', D('20'))
        base = d.Baseline('b', 'p', D('1'), 'a', t, 'sheet')
        a = d.ImportReceipt('a', 'p', 'A', D('1'), D('2'), D('3'), 'USD')
        b = replace(a, id='other', currency='EUR', quantity=D('2'), amount=D('4'))
        reverse = d.LedgerReversal('r', 'b', 'a', t, 'correction')
        row = reporting.preview((p,), (base, a, b, reverse), (), (), ())['imports']['p']
        self.assertIsNone(row['baseline'])
        self.assertIsNone(row['remaining'])
        self.assertEqual(row['consumed'], D('3'))
        self.assertEqual(row['brands']['A'], {'quantity': D('3'), 'net_kg': D('4'),
                                              'amounts': {'USD': D('3'), 'EUR': D('4')}})
        row = reporting.preview((p,), (base, a, b, reverse, replace(base, id='new', used=D('0'))), (), (), ())['imports']['p']
        self.assertEqual(row['baseline'], D('0'))
        self.assertEqual(row['remaining'], D('17'))

    def test_weight_and_export_reversal_are_reflected(self):
        t = '2026-01-01T00:00:00Z'
        wb = d.WeightBaseline('b', 'A', 'YARN', D('5'), 'a', t, 'sheet')
        wi = d.WeightInflow('i', 'A', 'YARN', D('2'), 'a', t, 'sheet')
        wu = d.WeightUse('u', 'A', 'YARN', D('1'), 'a', t, 'sheet')
        wr = d.LedgerReversal('r', 'i', 'a', t, 'correction')
        ep = d.OpaExportPermit('p', D('10'))
        eb = d.OpaExportBaseline('b', 'p', D('2'), 'a', t, 'sheet')
        ee = d.OpaExport('e', 'p', 'GB', D('3'), ('OPA PANELS',))
        er = d.LedgerReversal('r', 'e', 'a', t, 'correction')
        result = reporting.preview((), (), (wb, wi, wu, wr), (ep,), (eb, ee, er))
        self.assertEqual(result['weights'][('A', 'YARN')], {'unit': 'KG', 'baseline_kg': D('5'), 'inflow_kg': D('0'), 'use_kg': D('1'), 'remaining_kg': D('4')})
        self.assertEqual(result['opa_exports']['p'], {'unit': 'PCS', 'approved': D('10'), 'baseline': D('2'), 'consumed': D('0'), 'remaining': D('8')})

    def test_invalid_streams_fail_closed(self):
        t = '2026-01-01T00:00:00Z'
        p = d.Permit('p', 'YARN', 'KG', D('2'))
        receipt = d.ImportReceipt('a', 'p', 'A', D('3'), D('1'), D('1'), 'USD')
        wb = d.WeightBaseline('b', 'A', 'YARN', D('1'), 'a', t, 'sheet')
        wu = d.WeightUse('u', 'A', 'YARN', D('2'), 'a', t, 'sheet')
        ep = d.OpaExportPermit('ep', D('4'))
        ee = d.OpaExport('e', 'ep', 'US', D('1'), ('OPA PANELS',))
        for args in [((p,), (receipt,), (), (), ()),
                     ((), (), (wb, wu), (), ()),
                     ((), (), (), (ep,), (ee,)),
                     ((p,), (receipt, receipt), (), (), ()),
                     ((p, p), (), (), (), ())]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                reporting.preview(*args)

    def test_exact_arithmetic_under_hostile_decimal_context(self):
        p = d.Permit('p', 'YARN', 'KG', D('1000'))
        b = d.Baseline('b', 'p', D('0'), 'a', '2026-01-01T00:00:00Z', 'sheet')
        a = d.ImportReceipt('a', 'p', 'A', D('0.001'), D('0.001'), D('1000.01'), 'USD')
        c = replace(a, id='c', currency='EUR')
        with localcontext() as ctx:
            ctx.prec = 2
            ctx.Emax = 2
            ctx.Emin = -2
            ctx.traps[Inexact] = True
            ctx.traps[Rounded] = True
            row = reporting.preview((p,), (b, a, c), (), (), ())['imports']['p']
        self.assertEqual(row['remaining'], D('999.998'))
        self.assertEqual(row['brands']['A']['quantity'], D('0.002'))
        self.assertEqual(row['brands']['A']['amounts'], {'USD': D('1000.01'), 'EUR': D('1000.01')})


if __name__ == '__main__':
    unittest.main()
