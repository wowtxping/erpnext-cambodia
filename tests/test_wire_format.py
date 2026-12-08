"""Offline synthetic serialization contract; no framework or live records."""
import json
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'apps' / 'knitwear_shipping'))


def test_permit_view_wire_preserves_exact_values_and_thresholds():
    from knitwear_shipping.domain.page_view import permits_view
    from knitwear_shipping.domain.wire_format import encode

    def row(name, approved, consumed):
        return {'name': name, 'unit': 'KG', 'approved': Decimal(approved),
                'baseline': Decimal('0'), 'consumed': Decimal(consumed) if consumed else None,
                'expiry': date(2026, 1, 2)}
    view = permits_view([row('third', '3', '1'), row('almost', '100', '89.999'),
                         row('half', '100', '50'), row('ninety', '100', '90'),
                         row('unknown', '100', None)], [], date(2026, 1, 1))
    result = json.loads(encode(view))
    rows = {r['name']: r for r in result['opa']}
    assert rows['third']['usage_display'] == '33.33%'
    assert rows['third']['usage_rate'] == '33.33%'
    assert rows['third']['usage_exact'] == {'numerator': '1', 'denominator': '3'}
    assert rows['almost']['usage_display'] == '89.99%'
    assert rows['almost']['usage_color'] == 'yellow'
    assert rows['half']['usage_display'] == '50.00%'
    assert rows['half']['usage_color'] == 'yellow'
    assert rows['ninety']['usage_display'] == '90.00%'
    assert rows['ninety']['usage_color'] == 'red'
    assert rows['unknown']['usage_display'] is None
    assert rows['unknown']['usage_exact'] is None
    assert rows['almost']['consumed'] == '89.999'
    assert rows['almost']['expiry'] == '2026-01-02'


def test_python_json_renders_in_node():
    import subprocess
    from knitwear_shipping.domain.page_view import permits_view
    from knitwear_shipping.domain.wire_format import encode
    rows = [{'name': name, 'unit': 'KG', 'approved': Decimal('100'),
             'baseline': Decimal('0'), 'consumed': Decimal(amount), 'expiry': date(2026, 1, 2)}
            for name, amount in [('almost', '89.999'), ('half', '50'), ('ninety', '90')]]
    rows.append({'name': 'third', 'unit': 'KG', 'approved': Decimal('3'),
                 'baseline': Decimal('0'), 'consumed': Decimal('1'), 'expiry': None})
    rows.append({'name': 'unknown', 'unit': 'KG', 'approved': Decimal('3'),
                 'baseline': Decimal('0'), 'consumed': None, 'expiry': None})
    view = permits_view(rows, [], date(2026, 1, 1))
    script = Path(__file__).with_name('test_wire_format_node.cjs')
    result = subprocess.run(['node', str(script)], input=encode(view), text=True,
                            capture_output=True, check=True)
    assert 'wire renderer passed' in result.stdout


def test_documents_and_overview_wire_preserve_amounts_and_unknowns():
    from knitwear_shipping.domain.monthly_comparison import Record, monthly_report
    from knitwear_shipping.domain.page_view import documents_view, overview_view
    from knitwear_shipping.domain.wire_format import encode
    record = Record('import', date(2026, 1, 3), 'I1', 'D1', 'B', 'YARN', 'US',
                    'USD', 'invoice', Decimal('123.45600'), None, None)
    documents = json.loads(encode(documents_view(monthly_report([record]))))
    assert documents[0]['entries'][0]['date'] == '2026-01-03'
    assert documents[0]['entries'][0]['invoice_amount'] == '123.45600'
    assert documents[0]['entries'][0]['net_kg'] is None
    assert documents[0]['net_kg']['status'] == 'incomplete'
    summary = {'imports': {'p': {'unit': 'KG', 'approved': Decimal('100.10'), 'remaining': None}},
               'opa_exports': {}, 'weights': {}}
    overview = json.loads(encode(overview_view(summary)))
    assert overview['imports'][0]['approved'] == '100.10'
    assert overview['imports'][0]['remaining'] is None
    assert overview['imports'][0]['remaining_status'] == 'unknown'


def test_json_types_are_lossless_and_invalid_values_rejected():
    from copy import deepcopy
    from datetime import datetime
    from knitwear_shipping.domain.wire_format import encode
    model = {'values': [Decimal('1.2300'), Decimal('1E+100'), None, 0, 2**60,
                        date(2026, 2, 3), True]}
    before = deepcopy(model)
    assert json.loads(encode(model)) == {'values': ['1.2300', '1E+100', None, 0,
                                                  str(2**60), '2026-02-03', True]}
    assert model == before
    for invalid in (float('nan'), 1.5, Decimal('NaN'), Decimal('Infinity'),
                    datetime(2026, 1, 1), {1: 'bad'}, {'usage_rate': 0.5},
                    {'usage_rate': None, 'usage_display': 'wrong'}):
        try:
            encode(invalid)
        except (TypeError, ValueError):
            pass
        else:
            raise AssertionError(f'accepted invalid value {invalid!r}')


def load_tests(loader, standard_tests, pattern):
    """Include function-style wire checks in standard unittest discovery."""
    for test in (
        test_permit_view_wire_preserves_exact_values_and_thresholds,
        test_python_json_renders_in_node,
        test_documents_and_overview_wire_preserve_amounts_and_unknowns,
        test_json_types_are_lossless_and_invalid_values_rejected,
    ):
        standard_tests.addTest(unittest.FunctionTestCase(test))
    return standard_tests
