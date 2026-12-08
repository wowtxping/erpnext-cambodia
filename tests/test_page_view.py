"""Offline synthetic view-model tests, not Frappe integration tests."""
import sys
import unittest
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'apps' / 'knitwear_shipping'))


class PageViewTests(unittest.TestCase):
    def test_permits_keep_groups_and_exact_thresholds(self):
        from knitwear_shipping.domain.page_view import permits_view
        today = date(2026, 1, 1)
        def row(name, used, expiry):
            return {'name': name, 'approved': Decimal('100'), 'baseline': Decimal('0'),
                    'consumed': Decimal(used) if used is not None else None, 'expiry': expiry}
        opa = [row('unknown', None, None), row('half', '50', today + timedelta(days=45)),
               row('below', '49.999999', today + timedelta(days=46)),
               row('ninety', '90', today - timedelta(days=1))]
        master = [row('master', '100', today)]
        result = permits_view(opa, master, today)
        self.assertEqual([r['name'] for r in result['opa']], ['ninety', 'half', 'below', 'unknown'])
        self.assertEqual([r['usage_color'] for r in result['opa']], ['red', 'yellow', 'green', 'unknown'])
        self.assertEqual(result['opa'][1]['expiry_color'], 'red')
        self.assertEqual(result['opa'][0]['expiry_status'], 'expired')
        self.assertEqual(result['opa'][2]['expiry_color'], 'none')
        self.assertEqual([r['name'] for r in result['master']], ['master'])
        self.assertIsNone(result['opa'][-1]['usage_rate'])

    def test_document_entries_show_invoice_amount_and_declaration_weight(self):
        from dataclasses import replace
        from knitwear_shipping.domain.monthly_comparison import Record, monthly_report
        from knitwear_shipping.domain.page_view import documents_view
        record = Record('import', date(2026, 1, 3), 'I1', 'D1', 'A', 'YARN', 'US',
                        'USD', 'invoice', Decimal('123.456'), Decimal('0'), None)
        second = replace(record, declaration_id='D2', net_kg=Decimal('2.5'))
        unknown = replace(record, invoice_id='I2', declaration_id='D3',
                          currency='EUR', basis='customs', amount=None, net_kg=None)
        month = documents_view(monthly_report([record, second, unknown]))[0]
        self.assertEqual([(e['invoice_id'], e['declaration_id'], e['invoice_amount'],
                           e['invoice_currency'], e['invoice_basis'], e['amount_scope'], e['net_kg'])
                          for e in month['entries']],
                         [('I1', 'D1', Decimal('123.456'), 'USD', 'invoice',
                           'invoice_total_not_additive_by_declaration', Decimal('0')),
                          ('I1', 'D2', Decimal('123.456'), 'USD', 'invoice',
                           'invoice_total_not_additive_by_declaration', Decimal('2.5')),
                          ('I2', 'D3', None, 'EUR', 'customs',
                           'invoice_total_not_additive_by_declaration', None)])
        for entry in month['entries']:
            for ambiguous_key in ('amount', 'currency', 'basis'):
                self.assertNotIn(ambiguous_key, entry)
        self.assertEqual(month['amounts'], [
            {'currency': 'EUR', 'basis': 'customs', 'value': None, 'status': 'incomplete'},
            {'currency': 'USD', 'basis': 'invoice', 'value': Decimal('123.456'), 'status': 'complete'},
        ])
        self.assertEqual(month['net_kg']['status'], 'incomplete')

    def test_permit_amounts_show_shared_quota_and_unknowns_without_rounding(self):
        from decimal import localcontext
        from knitwear_shipping.domain.page_view import permits_view
        today = date(2026, 1, 1)
        rows = [
            {'name': 'known', 'unit': 'KG', 'approved': Decimal('100.00001'),
             'baseline': Decimal('10.12345'), 'consumed': Decimal('20.00001'), 'expiry': None},
            {'name': 'unknown', 'unit': 'PCS', 'approved': Decimal('20'),
             'baseline': None, 'consumed': Decimal('0'), 'expiry': None},
            {'name': 'zero', 'unit': 'PCS', 'approved': Decimal('0'),
             'baseline': Decimal('0'), 'consumed': Decimal('0'), 'expiry': None},
            {'name': 'approval unknown', 'unit': 'KG', 'approved': None,
             'baseline': Decimal('1'), 'consumed': Decimal('2'), 'expiry': None},
        ]
        with localcontext() as ctx:
            ctx.prec = 3
            view = permits_view(rows, (), today)
        by_name = {row['name']: row for row in view['opa']}
        known = by_name['known']
        self.assertEqual(tuple(known[k] for k in ('unit', 'approved', 'baseline', 'consumed', 'total_used', 'remaining')),
                         ('KG', Decimal('100.00001'), Decimal('10.12345'), Decimal('20.00001'),
                          Decimal('30.12346'), Decimal('69.87655')))
        self.assertEqual(by_name['unknown']['consumed'], Decimal('0'))
        self.assertIsNone(by_name['unknown']['baseline'])
        self.assertIsNone(by_name['unknown']['total_used'])
        self.assertIsNone(by_name['unknown']['remaining'])
        self.assertEqual(by_name['zero']['total_used'], Decimal('0'))
        self.assertEqual(by_name['zero']['remaining'], Decimal('0'))
        self.assertEqual(by_name['approval unknown']['total_used'], Decimal('3'))
        self.assertIsNone(by_name['approval unknown']['remaining'])
        self.assertNotIn('brands', known)

    def test_real_empty_reporting_preview_is_accepted(self):
        from knitwear_shipping.domain.reporting import preview
        from knitwear_shipping.domain.page_view import overview_view
        self.assertEqual(overview_view(preview((), (), (), (), ())),
                         {'imports': [], 'opa_exports': [], 'weights': []})

    def test_permit_view_does_not_change_input_or_round_alerts(self):
        from knitwear_shipping.domain.page_view import permits_view
        from copy import deepcopy
        today = date(2026, 1, 1)
        rows = [{'name': 'x', 'approved': Decimal('100'), 'baseline': Decimal('0'),
                 'consumed': Decimal('89.999999'), 'expiry': today},
                {'name': 'y', 'approved': Decimal('100'), 'baseline': Decimal('0'),
                 'consumed': Decimal('50'), 'expiry': today + timedelta(days=45)}]
        original = deepcopy(rows)
        result = permits_view(rows, (), today)
        self.assertEqual([r['usage_color'] for r in result['opa']], ['yellow', 'yellow'])
        self.assertEqual([r['expiry_color'] for r in result['opa']], ['red', 'red'])
        self.assertEqual(rows, original)
        result['opa'][0]['name'] = 'changed'
        self.assertEqual(rows, original)

    def test_overview_shows_unknown_and_preserves_distinct_pools(self):
        from knitwear_shipping.domain.page_view import overview_view
        from copy import deepcopy
        summary = {'imports': {'i': {'unit': 'KG', 'approved': Decimal('10'), 'baseline': None,
                                     'consumed': Decimal('0'), 'remaining': None}},
                   'opa_exports': {'e': {'unit': 'PCS', 'approved': Decimal('50'), 'baseline': Decimal('0'),
                                         'consumed': Decimal('0'), 'remaining': Decimal('50')}},
                   'weights': {('brand', 'YARN'): {'remaining_kg': None}}}
        original = deepcopy(summary)
        view = overview_view(summary)
        self.assertEqual(view['imports'][0]['remaining'], None)
        self.assertEqual(view['imports'][0]['remaining_status'], 'unknown')
        self.assertEqual(view['opa_exports'][0]['remaining'], Decimal('50'))
        self.assertEqual(view['opa_exports'][0]['unit'], 'PCS')
        self.assertEqual(view['weights'][0]['remaining_status'], 'unknown')
        self.assertEqual(summary, original)

    def test_documents_preserve_labels_unknowns_and_hide_urls(self):
        from knitwear_shipping.domain.monthly_comparison import Record, monthly_report
        from knitwear_shipping.domain.page_view import documents_view
        from dataclasses import replace
        from copy import deepcopy
        record = Record('import', date(2026, 1, 3), 'I1', 'D1', 'A', 'YARN', 'US',
                        'USD', 'invoice', None, None, 'javascript:alert(1)')
        rows = monthly_report([record, replace(record, invoice_id='I2', declaration_id='D2',
                                               basis='customs', amount=Decimal('5'), net_kg=Decimal('1'))])
        original = deepcopy(rows)
        view = documents_view(rows)
        month = view[0]
        self.assertEqual(month['amounts'], [{'currency': 'USD', 'basis': 'customs', 'value': Decimal('5'), 'status': 'complete'},
                                           {'currency': 'USD', 'basis': 'invoice', 'value': None, 'status': 'incomplete'}])
        self.assertEqual(month['net_kg'], {'value': None, 'status': 'incomplete'})
        self.assertEqual(month['entries'][0]['scan_status'], 'unverified')
        self.assertNotIn('javascript:', repr(view))
        self.assertEqual(rows, original)


if __name__ == '__main__':
    unittest.main()
