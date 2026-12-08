import sys
import unittest
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'apps' / 'knitwear_shipping'))


def records():
    return (
        {'doctype': 'Shipping Permit Usage', 'company': 'C', 'brand': 'A',
         'permit_type': 'CDC Permit', 'permit': 'P', 'usage_scope': 'CDC Import',
         'permit_line_reference': 'PL', 'import_document': 'S',
         'source_line_reference': 'SL', 'uom': 'KG', 'net_weight_uom': 'KG', 'currency': 'USD'},
        {'doctype': 'CDC Permit', 'name': 'P', 'company': 'C', 'brand': 'OTHER'},
        {'doctype': 'CDC Permit Line', 'name': 'PL', 'parent': 'P', 'parenttype': 'CDC Permit',
         'parentfield': 'lines', 'category': 'Yarn', 'uom': 'KG', 'net_weight_uom': 'KG', 'currency': 'USD'},
        {'doctype': 'Shipping Import Document', 'name': 'S', 'company': 'C', 'brand': 'A'},
        {'doctype': 'Shipping Import Line', 'name': 'SL', 'parent': 'S', 'parenttype': 'Shipping Import Document',
         'parentfield': 'lines', 'category': 'Yarn', 'uom': 'KG', 'net_weight_uom': 'KG', 'currency': 'USD'},
    )


def validate_with_trusted_values(*rows):
    from knitwear_shipping.domain.source_validation import TrustedCDCValues, validate_cdc_import_relationship
    return validate_cdc_import_relationship(
        *rows, trusted_values=TrustedCDCValues(
            frozenset({'KG', 'VAL', 'DZN', 'BOX'}), frozenset({'USD'}), frozenset({'Yarn'})))


class RelationshipTests(unittest.TestCase):
    def test_trusted_master_can_include_nonstandard_units(self):
        for unit in ('VAL', 'DZN', 'BOX'):
            rows = records()
            for i in (0, 2, 4):
                rows[i]['uom'] = unit
            with self.subTest(unit=unit):
                self.assertIsNone(validate_with_trusted_values(*rows))

    def test_master_values_are_required_and_must_be_well_formed(self):
        from knitwear_shipping.domain.source_validation import TrustedCDCValues, validate_cdc_import_relationship
        with self.assertRaises(TypeError):
            validate_cdc_import_relationship(*records())
        for value in (None, {}, {'units': ['KG']}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_cdc_import_relationship(*records(), trusted_values=value)
        class Spoof(str):
            pass
        for bad in (frozenset(), frozenset({''}), frozenset({'  '}),
                    frozenset({' KG'}), frozenset({Spoof('KG')}), {'KG'}, None):
            for field in ('units', 'currencies', 'categories'):
                args = dict(units=frozenset({'KG'}), currencies=frozenset({'USD'}),
                            categories=frozenset({'Yarn'}))
                args[field] = bad
                with self.subTest(field=field, bad=bad), self.assertRaises(ValueError):
                    TrustedCDCValues(**args)

    def test_matching_values_must_be_raw_exact_strings(self):
        class Spoof(str):
            pass
        for field, indices in (('uom', (0, 2, 4)), ('net_weight_uom', (0, 2, 4)),
                               ('currency', (0, 2, 4)), ('category', (2, 4))):
            for value in ('', '  ', ' unknown ', Spoof('KG'), None, 123):
                rows = records()
                for i in indices:
                    rows[i][field] = value
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    validate_with_trusted_values(*rows)

    def test_matching_unsupported_values_are_rejected(self):
        from knitwear_shipping.domain.source_validation import (
            TrustedCDCValues, validate_cdc_import_relationship,
        )
        trusted = TrustedCDCValues(
            units=frozenset({'KG', 'VAL', 'DZN', 'BOX'}),
            currencies=frozenset({'USD'}), categories=frozenset({'Yarn'}),
        )
        for field, indices in (('uom', (0, 2, 4)), ('net_weight_uom', (0, 2, 4)),
                               ('currency', (0, 2, 4)), ('category', (2, 4))):
            rows = records()
            for i in indices:
                rows[i][field] = 'FABRICATED'
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_cdc_import_relationship(*rows, trusted_values=trusted)

    def test_valid_trusted_rows_accept_shared_permit_without_brand_partition(self):
        self.assertIsNone(validate_with_trusted_values(*records()))

    def test_rejects_foreign_missing_or_wrong_relationships(self):
        changes = [(0, 'permit', 'X'), (0, 'permit_type', 'OPA Permit'), (0, 'usage_scope', 'OPA Import'),
                   (0, 'permit_line_reference', 'X'), (0, 'import_document', 'X'),
                   (0, 'source_line_reference', 'X'), (1, 'company', 'X'), (3, 'company', 'X'),
                   (0, 'brand', 'X'), (2, 'parent', 'X'), (2, 'parenttype', 'X'),
                   (2, 'parentfield', 'X'), (4, 'parent', 'X'), (4, 'parenttype', 'X'),
                   (4, 'parentfield', 'X'), (2, 'category', 'Other'), (4, 'doctype', 'Other')]
        for index, field, bad in changes:
            for value in (bad, None, ''):
                rows = records()
                rows[index][field] = value
                with self.subTest(index=index, field=field, value=value), self.assertRaises(ValueError):
                    validate_with_trusted_values(*rows)

    def test_units_and_currency_must_match_and_be_known(self):
        for index in (0, 2, 4):
            for field in ('uom', 'net_weight_uom', 'currency'):
                for value in ('different', None, ''):
                    rows = records()
                    rows[index][field] = value
                    with self.subTest(index=index, field=field, value=value), self.assertRaises(ValueError):
                        validate_with_trusted_values(*rows)

    def test_missing_and_non_plain_values_fail_closed(self):
        class Spoof(str):
            def __eq__(self, other):
                raise AssertionError('must not call overridden equality')
        for index, field in ((0, 'brand'), (1, 'name'), (2, 'parent'), (3, 'company'), (4, 'currency')):
            for value in (Spoof('x'), ' x '):
                rows = records()
                rows[index][field] = value
                with self.subTest(index=index, field=field), self.assertRaises(ValueError):
                    validate_with_trusted_values(*rows)
            rows = records()
            del rows[index][field]
            with self.assertRaises(ValueError):
                validate_with_trusted_values(*rows)
        with self.assertRaises(ValueError):
            validate_with_trusted_values(None, *records()[1:])


class DecimalValidationTests(unittest.TestCase):
    def test_exact_decimal_wire_value(self):
        from knitwear_shipping.domain.source_validation import parse_decimal_wire
        self.assertEqual(parse_decimal_wire('123.40', precision=5, scale=2), Decimal('123.40'))

    def test_rejects_inexact_invalid_and_out_of_range_wire_values(self):
        from knitwear_shipping.domain.source_validation import parse_decimal_wire
        for value in (1.1, 1, True, None, Decimal('1.0'), '', 'NaN', 'Infinity', '-1',
                      '+1', '1e2', ' 1', '1.', '.1', '1.234', '1000.00', '１', '0' * 129):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_decimal_wire(value, precision=5, scale=2)

    def test_policy_must_be_explicit_and_valid(self):
        from knitwear_shipping.domain.source_validation import parse_decimal_wire
        for precision, scale in ((0, 0), (2, -1), (2, 3), (True, 1), (3, True), (129, 0)):
            with self.subTest(precision=precision, scale=scale), self.assertRaises(ValueError):
                parse_decimal_wire('0', precision=precision, scale=scale)

    def test_boundaries_and_leading_zeroes(self):
        from knitwear_shipping.domain.source_validation import parse_decimal_wire
        self.assertEqual(parse_decimal_wire('000.00', precision=2, scale=2), Decimal('0.00'))
        self.assertEqual(parse_decimal_wire('999.99', precision=5, scale=2), Decimal('999.99'))
        with self.assertRaises(ValueError):
            parse_decimal_wire('1', precision=2, scale=2)
