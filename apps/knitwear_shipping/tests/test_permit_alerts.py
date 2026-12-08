import sys
import unittest
from datetime import date, datetime
from decimal import Decimal, localcontext, Inexact, Rounded
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from knitwear_shipping.domain.permit_alerts import usage_alert


class UsageTests(unittest.TestCase):
    def test_usage_at_half_is_yellow(self):
        self.assertEqual(usage_alert(Decimal('100'), Decimal('50'), Decimal('0')).color, 'yellow')

    def test_thresholds_and_overuse_are_exact(self):
        for used, color in [('49.999', 'green'), ('49.999999999999999999999999999', 'green'),
                            ('50', 'yellow'), ('89.999', 'yellow'),
                            ('89.999999999999999999999999999', 'yellow'), ('90', 'red'),
                            ('120', 'red')]:
            with self.subTest(used=used):
                alert = usage_alert(Decimal(100), Decimal(used), Decimal(0))
                self.assertEqual(alert.color, color)
                self.assertEqual(alert.rate, Fraction(Decimal(used)) / 100)

    def test_unknown_inputs_and_zero_approval(self):
        for approved, baseline, consumed in [(None, 1, 1), (0, 0, 0), (1, None, 0), (1, 0, None)]:
            with self.subTest(values=(approved, baseline, consumed)):
                alert = usage_alert(approved, baseline, consumed)
                self.assertIsNone(alert.rate)
                self.assertEqual(alert.color, 'unknown')

    def test_invalid_quantities_rejected_even_if_another_is_unknown(self):
        for values in [(-1, 0, 0), (1, -1, 0), (1, 0, -1), (None, -1, 0),
                       (1, Decimal('NaN'), 0), (1, Decimal('Infinity'), 0), (1.0, 0, 0), (True, 0, 0)]:
            with self.subTest(values=values), self.assertRaises(ValueError):
                usage_alert(*values)

    def test_hostile_decimal_context_does_not_round(self):
        with localcontext() as ctx:
            ctx.prec = 2
            ctx.Emax = 2
            ctx.Emin = -2
            ctx.traps[Inexact] = True
            ctx.traps[Rounded] = True
            a = usage_alert(Decimal('100000000000000000000'), Decimal('89999999999999999999'), Decimal('0'))
            self.assertEqual(a.color, 'yellow')
            self.assertEqual(a.rate, Fraction(89999999999999999999, 100000000000000000000))


class ExpiryTests(unittest.TestCase):
    def test_expiry_boundaries_and_unknown(self):
        from knitwear_shipping.domain.permit_alerts import expiry_alert
        today = date(2026, 1, 1)
        for expiry, status, color in [(None, 'unknown', 'unknown'), (date(2025, 12, 31), 'expired', 'red'),
                                      (today, 'expiring', 'red'), (date(2026, 2, 15), 'expiring', 'red'),
                                      (date(2026, 2, 16), 'valid', 'none')]:
            with self.subTest(expiry=expiry):
                result = expiry_alert(expiry, today)
                self.assertEqual((result.status, result.color), (status, color))

    def test_datetime_and_missing_today_rejected(self):
        from knitwear_shipping.domain.permit_alerts import expiry_alert
        for expiry, today in [(None, None), (datetime(2026, 1, 1), date(2026, 1, 1)),
                              (date(2026, 1, 1), datetime(2026, 1, 1))]:
            with self.subTest(expiry=expiry, today=today), self.assertRaises(ValueError):
                expiry_alert(expiry, today)


class SortingTests(unittest.TestCase):
    def test_sort_confirmed_rates_descending_unknown_last_stable(self):
        from knitwear_shipping.domain.permit_alerts import sort_by_usage
        rows = [('unknown1', usage_alert(None, 0, 0)), ('low', usage_alert(10, 2, 0)),
                ('high', usage_alert(10, 9, 0)), ('unknown2', usage_alert(10, None, 0)),
                ('equal', usage_alert(20, 18, 0))]
        self.assertEqual([row[0] for row in sort_by_usage(rows, key=lambda row: row[1])],
                         ['high', 'equal', 'low', 'unknown1', 'unknown2'])

    def test_shared_permit_uses_one_approval_for_combined_brand_consumption(self):
        self.assertEqual(usage_alert(100, 20, 35 + 35).rate, Fraction(9, 10))


if __name__ == '__main__':
    unittest.main()
