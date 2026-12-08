import sys
import unittest
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'apps' / 'knitwear_shipping'))


class ExactQuantityTests(unittest.TestCase):
    def test_encode_rejects_prebuilt_huge_decimals_without_amplification(self):
        import tracemalloc
        from decimal import localcontext
        from knitwear_shipping.domain.exact_quantity import encode

        values = (Decimal('9' * 1_000_000), Decimal('1.' + '0' * 1_000_000))
        with localcontext() as ctx:
            ctx.prec = 1_000_000
            for value in values:
                with self.subTest(case='magnitude' if value is values[0] else 'scale'):
                    tracemalloc.start()
                    try:
                        with self.assertRaises(TypeError):
                            encode(value, 'weight')
                        _, peak = tracemalloc.get_traced_memory()
                    finally:
                        tracemalloc.stop()
                    self.assertLess(peak, 256 * 1024)

    def test_rejects_prebuilt_huge_text_without_copying(self):
        import tracemalloc
        values = ('9' * 1_000_000, '1.' + '0' * 1_000_000)
        from knitwear_shipping.domain.exact_quantity import decode, encode
        for value in values:
            for fn in (decode, encode):
                with self.subTest(fn=fn.__name__, case='magnitude' if value is values[0] else 'scale'):
                    tracemalloc.start()
                    try:
                        with self.assertRaises(ValueError):
                            fn(value, 'weight')
                        _, peak = tracemalloc.get_traced_memory()
                    finally:
                        tracemalloc.stop()
                    self.assertLess(peak, 256 * 1024)

    def test_exact_decode_and_canonical_encoding(self):
        from knitwear_shipping.domain.exact_quantity import decode, encode

        value = decode('00012.340000', 'weight')
        self.assertEqual(value, Decimal('12.34'))
        self.assertEqual(encode('12.34', 'weight'), '12.34')

    def test_tiny_overage_remains_distinct(self):
        from knitwear_shipping.domain.exact_quantity import decode, encode
        self.assertGreater(decode('10.000001', 'weight'), decode('10', 'weight'))
        self.assertEqual(encode('10.000001', 'weight'), '10.000001')

    def test_context_independence(self):
        from decimal import localcontext, Inexact, Rounded
        from knitwear_shipping.domain.exact_quantity import decode, encode
        with localcontext() as ctx:
            ctx.prec = 2
            ctx.traps[Inexact] = ctx.traps[Rounded] = True
            self.assertEqual(encode('123456789012.123456', 'amount'),
                             '123456789012.123456')

    def test_bounds_and_integral_units(self):
        from knitwear_shipping.domain.exact_quantity import decode, encode
        for kind in ('amount', 'weight', 'quantity', 'pcs', 'panels'):
            self.assertEqual(encode('999999999999', kind), '999999999999')
            for text in ('1000000000000', '0.0000001', '9' * 100):
                with self.subTest(kind=kind, text=text), self.assertRaises(ValueError):
                    decode(text, kind)
        for kind in ('pcs', 'panels'):
            self.assertEqual(encode('1', kind), '1')
            with self.assertRaises(ValueError):
                decode('1.000001', kind)
        for kind in ('amount', 'weight', 'quantity'):
            self.assertEqual(encode('0.000001', kind), '0.000001')

    def test_invalid_text_and_values(self):
        from knitwear_shipping.domain.exact_quantity import decode, encode
        class BadDecimal(Decimal):
            def __lt__(self, other):
                raise AssertionError('operator must not run')
        class BadString(str):
            pass
        for text in ('-0', '-1', '+1', '1e0', '1E+1', 'NaN', 'Infinity', '', '.1', '1.',
                     ' 1', '1\n', '１', '1_0'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                decode(text, 'weight')
        for bad in (True, 1.0, None, 1, Decimal('1'), BadString('1')):
            with self.subTest(bad=bad), self.assertRaises(TypeError):
                decode(bad, 'weight')
        for bad in (True, 1.0, None, Decimal('1'), BadDecimal('1'), BadString('1')):
            with self.subTest(bad=bad), self.assertRaises(TypeError):
                encode(bad, 'weight')
        for bad in ('-0', '-1', 'NaN', 'Infinity', '1E+100', '1E-1000000',
                    '00', '01', '0.0', '1.20', '001.000'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                encode(bad, 'weight')
        for kind in ('USD', 'KG', '', None, True):
            with self.subTest(kind=kind), self.assertRaises((ValueError, TypeError)):
                decode('1', kind)

    def test_zero_and_decimal_exponent_encoding(self):
        from knitwear_shipping.domain.exact_quantity import decode, encode
        self.assertEqual(encode('0', 'amount'), '0')
        self.assertEqual(encode('1000', 'quantity'), '1000')
        self.assertEqual(encode('0.000001', 'quantity'), '0.000001')
