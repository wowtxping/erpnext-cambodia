import sys
import unittest
from datetime import date
from decimal import Decimal as D, localcontext, Inexact, Rounded
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'apps' / 'knitwear_shipping'))
from knitwear_shipping.domain import monthly_comparison as m


def record(**changes):
    base = m.Record('import', date(2026, 1, 3), 'I1', 'D1', 'A', 'YARN', 'US',
                    'USD', 'commercial_invoice', D('100'), D('2'), 'https://drive.google.com/file/d/example/view')
    return replace(base, **changes)


class MonthlyComparisonTests(unittest.TestCase):
    def test_monthly_invoice_total_is_counted_once_across_declarations(self):
        row = m.monthly_report([record(), record(declaration_id='D2', net_kg=D('3'), category='MACHINERY')])[('2026-01', 'import')]
        self.assertEqual(row.amounts[('USD', 'commercial_invoice')].known_total, D('100'))
        self.assertEqual(row.net_kg.known_total, D('5'))
        self.assertTrue(row.net_kg.complete)

    def test_unknown_amount_weight_and_scan_are_explicit(self):
        row = m.monthly_report([record(amount=None, net_kg=None, scan_link=None)])[('2026-01', 'import')]
        self.assertFalse(row.amounts[('USD', 'commercial_invoice')].complete)
        self.assertEqual(row.amounts[('USD', 'commercial_invoice')].known_total, D('0'))
        self.assertFalse(row.net_kg.complete)
        self.assertTrue(row.entries[0].scan_missing)
        self.assertIsNone(row.entries[0].record.scan_link)

    def test_currency_and_basis_are_separate_and_incomparable(self):
        rows = m.monthly_report([record(), record(direction='export', invoice_id='E', declaration_id='X', currency='EUR'),
                                 record(invoice_id='I2', declaration_id='D2', basis='customs', amount=D('9'))])
        imp = rows[('2026-01', 'import')]
        exp = rows[('2026-01', 'export')]
        self.assertEqual(set(imp.amounts), {('USD', 'commercial_invoice'), ('USD', 'customs')})
        with self.assertRaises(ValueError): m.compare_amounts(imp, exp, ('USD', 'commercial_invoice'), ('EUR', 'commercial_invoice'))
        with self.assertRaises(ValueError): m.compare_amounts(imp, imp, ('USD', 'commercial_invoice'), ('USD', 'customs'))
        self.assertEqual(m.compare_amounts(imp, imp, ('USD', 'commercial_invoice'), ('USD', 'commercial_invoice')), D('0'))
        unknown = m.monthly_report([record(amount=None)])[('2026-01', 'import')]
        with self.assertRaises(ValueError): m.compare_amounts(unknown, imp, ('USD', 'commercial_invoice'), ('USD', 'commercial_invoice'))

    def test_comparison_rejects_spoofed_label_components(self):
        class EqualString(str):
            def __eq__(self, other):
                return True
            __hash__ = str.__hash__

        rows = m.monthly_report([record(), record(direction='export', invoice_id='E',
                                                  declaration_id='X', currency='EUR')])
        usd, eur = rows[('2026-01', 'import')], rows[('2026-01', 'export')]
        usd_label = ('USD', 'commercial_invoice')
        eur_label = (EqualString('EUR'), 'commercial_invoice')
        with self.assertRaises(ValueError):
            m.compare_amounts(usd, eur, usd_label, eur_label)
        with self.assertRaises(ValueError):
            m.compare_amounts(eur, usd, eur_label, usd_label)
        with self.assertRaises(ValueError):
            m.compare_amounts(usd, usd, usd_label, ('USD', EqualString('commercial_invoice')))

    def test_comparison_rejects_row_subclass_with_changing_amounts(self):
        reads = []
        label = ('USD', 'commercial_invoice')
        valid = m.monthly_report([record()])[('2026-01', 'import')]

        class ChangingRow(m.MonthlyRow):
            def __getattribute__(self, name):
                if name == 'amounts':
                    reads.append(name)
                    return {label: m.Total(D('100') if len(reads) == 1 else D('999'), True)}
                return super().__getattribute__(name)

        hostile = ChangingRow(valid.amounts, valid.net_kg, valid.entries)
        with self.assertRaises(ValueError):
            m.compare_amounts(hostile, valid, label, label)
        self.assertEqual(reads, [])

    def test_comparison_rejects_spoofed_nested_amounts(self):
        label = ('USD', 'commercial_invoice')
        valid = m.monthly_report([record()])[('2026-01', 'import')]

        class ChangingAmounts(dict):
            def __contains__(self, key):
                return True
            def __getitem__(self, key):
                return m.Total(D('999'), True)

        class ChangingTotal(m.Total):
            def __getattribute__(self, name):
                if name == 'known_total':
                    return D('999')
                return super().__getattribute__(name)

        for amounts in (ChangingAmounts(valid.amounts),
                        {label: ChangingTotal(D('100'), True)}):
            with self.subTest(amounts=type(amounts)), self.assertRaises(ValueError):
                m.compare_amounts(replace(valid, amounts=amounts), valid, label, label)

    def test_export_filter_is_intersection_and_does_not_filter_imports(self):
        a = record(direction='export', invoice_id='E1', declaration_id='E1')
        b = replace(a, invoice_id='E2', declaration_id='E2', brand='B')
        c = replace(a, invoice_id='E3', declaration_id='E3', date=date(2026, 2, 1))
        criteria = m.ExportFilter(date(2026, 1, 1), date(2026, 1, 31), 'A', 'YARN', 'US')
        rows = m.monthly_report([record(), a, b, c], criteria)
        self.assertEqual(len(rows[('2026-01', 'export')].entries), 1)
        self.assertEqual(len(rows[('2026-01', 'import')].entries), 1)
        self.assertNotIn(('2026-02', 'export'), rows)

    def test_filter_subclass_cannot_select_only_part_of_invoice(self):
        reads = []

        class ChangingFilter(m.ExportFilter):
            def __getattribute__(self, name):
                if name == 'brand':
                    reads.append(name)
                    return None if len(reads) <= 2 else 'B'
                return super().__getattribute__(name)

        first = record(direction='export')
        second = replace(first, declaration_id='D2', net_kg=D('3'))
        with self.assertRaises(ValueError):
            m.monthly_report([first, second], ChangingFilter())
        self.assertEqual(reads, [])

    def test_inconsistent_or_duplicate_identifiers_fail_before_filtering(self):
        r = record()
        cases = [[r, r], [r, replace(r, declaration_id='D2', amount=D('99'))],
                 [r, replace(r, declaration_id='D2', date=date(2026, 2, 1))],
                 [r, replace(r, declaration_id='D2', currency='EUR')],
                 [replace(r, direction='export'), replace(r, direction='export', declaration_id='D2', brand='B')]]
        for values in cases:
            with self.subTest(values=values), self.assertRaises(ValueError): m.monthly_report(values, m.ExportFilter(brand='A'))

    def test_record_subclass_cannot_change_amount_after_validation(self):
        reads = []

        class ChangingRecord(m.Record):
            def __getattribute__(self, name):
                if name == 'amount':
                    reads.append(name)
                    return D('100') if len(reads) < 3 else D('999')
                return super().__getattribute__(name)

        hostile = ChangingRecord(**vars(record()))
        with self.assertRaises(ValueError):
            m.monthly_report([hostile])
        self.assertEqual(reads, [])

    def test_decimal_subclass_cannot_spoof_invoice_amount(self):
        class EqualDecimal(D):
            def __eq__(self, other):
                return True

        for amounts in ((EqualDecimal('100'), D('999')), (D('999'), EqualDecimal('100'))):
            with self.subTest(amounts=amounts), self.assertRaises(ValueError):
                m.monthly_report([record(amount=amounts[0]),
                                  record(declaration_id='D2', amount=amounts[1])])

    def test_decimal_subclasses_rejected_at_both_input_boundaries(self):
        class HostileDecimal(D):
            def is_finite(self):
                raise AssertionError('must not call subclass method')

        good = dict(direction='import', date='2026-01-03', invoice_id='I', declaration_id='D', brand='A', category='YARN', country='US', currency='USD', basis='commercial_invoice', amount='1', net_kg='2', scan_link=None)
        for field in ('amount', 'net_kg'):
            with self.subTest(boundary='report', field=field), self.assertRaises(ValueError):
                m.monthly_report([record(**{field: HostileDecimal('1')})])
            with self.subTest(boundary='parse', field=field), self.assertRaises(ValueError):
                m.parse_record({**good, field: HostileDecimal('1')})

    def test_string_subclass_cannot_spoof_export_invoice_dimensions(self):
        class EqualString(str):
            def __eq__(self, other):
                return True
            __hash__ = str.__hash__

        first = record(direction='export', brand=EqualString('A'))
        second = record(direction='export', declaration_id='D2', brand='B')
        with self.assertRaises(ValueError):
            m.monthly_report([first, second])

    def test_string_subclass_cannot_spoof_direction(self):
        class EqualString(str):
            def __eq__(self, other):
                return True
            __hash__ = str.__hash__

        with self.assertRaises(ValueError):
            m.monthly_report([record(direction=EqualString('sideways'))])

    def test_string_subclass_cannot_spoof_scan_missing(self):
        class FalseString(str):
            def __bool__(self):
                return False

        with self.assertRaises(ValueError):
            m.monthly_report([record(scan_link=FalseString('scan'))])

    def test_decimal_string_subclass_cannot_spoof_length_limit(self):
        class ShortString(str):
            def __len__(self):
                return 1

        good = dict(direction='import', date='2026-01-03', invoice_id='I', declaration_id='D', brand='A', category='YARN', country='US', currency='USD', basis='commercial_invoice', amount=ShortString('0' * 2001 + '1'), net_kg='2', scan_link=None)
        with self.assertRaises(ValueError):
            m.parse_record(good)

    def test_parse_invalid_records_and_filters_are_rejected(self):
        good = dict(direction='import', date='2026-01-03', invoice_id='I', declaration_id='D', brand='A', category='YARN', country='US', currency='USD', basis='commercial_invoice', amount='1.2', net_kg='0', scan_link='javascript:alert(1)')
        parsed = m.parse_record(good)
        self.assertEqual(parsed.amount, D('1.2'))
        self.assertEqual(parsed.scan_link, 'javascript:alert(1)')  # untrusted opaque text, never fetched
        for changes in [dict(date='bad'), dict(amount='NaN'), dict(amount='-1'), dict(amount=1.2), dict(net_kg=True), dict(currency='usd'), dict(category='OTHER'), dict(direction='sideways'), dict(country='USA'), dict(invoice_id=' '), dict(basis=''), dict(extra=1)]:
            with self.subTest(changes=changes), self.assertRaises(ValueError): m.parse_record({**good, **changes})
        with self.assertRaises(ValueError): m.monthly_report([replace(record(), net_kg=D('Infinity'))])
        with self.assertRaises(ValueError): m.monthly_report([], m.ExportFilter(date(2026, 2, 1), date(2026, 1, 1)))

    def test_five_import_categories_and_hostile_decimal_context(self):
        values = [record(invoice_id=str(i), declaration_id=str(i), category=c, amount=D('1000.01'), net_kg=D('0.001')) for i, c in enumerate(('YARN', 'PURE CASHMERE YARN', 'MACHINERY', 'ACCESSORIES', 'OPA PANELS'))]
        with localcontext() as ctx:
            ctx.prec = 2
            ctx.Emax = 2
            ctx.Emin = -2
            ctx.traps[Inexact] = ctx.traps[Rounded] = True
            row = m.monthly_report(values)[('2026-01', 'import')]
        self.assertEqual(row.amounts[('USD', 'commercial_invoice')].known_total, D('5000.05'))
        self.assertEqual(row.net_kg.known_total, D('0.005'))
