"""Offline monthly comparison. No persistence, URL validation, or network access.

Each record is one declaration with its invoice's *whole* value repeated and
its own declaration net weight. Invoice IDs and declaration IDs must be stable
and unique within a direction across the entire supplied dataset. Amount labels
are caller-supplied; this module cannot establish that two bases are equivalent.
Scan links are opaque, untrusted text, not verified Google Drive URLs.
"""
from dataclasses import dataclass, fields
from datetime import date
from decimal import Decimal, InvalidOperation
import re
from typing import Mapping

from . import IMPORT_CATEGORIES


@dataclass(frozen=True)
class Record:
    direction: str
    date: date
    invoice_id: str
    declaration_id: str
    brand: str
    category: str
    country: str
    currency: str
    basis: str
    amount: Decimal | None
    net_kg: Decimal | None
    scan_link: str | None


@dataclass(frozen=True)
class ExportFilter:
    start: date | None = None
    end: date | None = None
    brand: str | None = None
    category: str | None = None
    country: str | None = None


@dataclass(frozen=True)
class Total:
    known_total: Decimal
    complete: bool


@dataclass(frozen=True)
class Entry:
    record: Record
    scan_missing: bool


@dataclass(frozen=True)
class MonthlyRow:
    amounts: dict[tuple[str, str], Total]
    net_kg: Total
    entries: tuple[Entry, ...]


def _text(value, name):
    if type(value) is not str or not value.strip() or value != value.strip():
        raise ValueError(f'invalid {name}')


def _decimal(value, name):
    if value is None:
        return
    if type(value) is not Decimal or not value.is_finite() or value < 0:
        raise ValueError(f'invalid {name}')
    exponent = value.as_tuple().exponent
    if (not isinstance(exponent, int) or len(value.as_tuple().digits) > 1000
            or abs(exponent) > 1000 or abs(value.adjusted()) > 1000):
        raise ValueError(f'invalid {name}')


def _validate_record(r):
    if type(r) is not Record:
        raise ValueError('expected Record')
    if type(r.direction) is not str or r.direction not in ('import', 'export') or type(r.date) is not date:
        raise ValueError('invalid direction or date')
    for name in ('invoice_id', 'declaration_id', 'brand', 'category', 'country', 'currency', 'basis'):
        _text(getattr(r, name), name)
    if not re.fullmatch(r'[A-Z]{2}', r.country) or not re.fullmatch(r'[A-Z]{3}', r.currency):
        raise ValueError('country and currency must use uppercase codes')
    if r.direction == 'import' and r.category not in IMPORT_CATEGORIES:
        raise ValueError('unknown import category')
    if r.scan_link is not None and type(r.scan_link) is not str:
        raise ValueError('invalid scan link')
    _decimal(r.amount, 'amount')
    _decimal(r.net_kg, 'net_kg')


def parse_record(data: Mapping) -> Record:
    """Parse a strict mapping: ISO date and decimal strings (or Decimals)."""
    if not isinstance(data, Mapping) or set(data) != {f.name for f in fields(Record)}:
        raise ValueError('record fields must match the schema exactly')
    values = dict(data)
    try:
        s = values['date']
        if not isinstance(s, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', s):
            raise ValueError('invalid date')
        values['date'] = date.fromisoformat(s)
        for name in ('amount', 'net_kg'):
            v = values[name]
            if v is not None:
                if type(v) not in (str, Decimal):
                    raise ValueError('decimal must be a string or Decimal')
                if type(v) is str and (len(v) > 2000 or not re.fullmatch(r'\d+(?:\.\d+)?', v)):
                    raise ValueError('invalid decimal string')
                values[name] = Decimal(v)
        result = Record(**values)
        _validate_record(result)
        return result
    except (TypeError, InvalidOperation, OverflowError) as exc:
        raise ValueError('invalid record') from exc


def _sum(values):
    """Exact fixed-point summation independent of the caller's Decimal context."""
    values = tuple(values)
    if not values:
        return Decimal(0)
    exponent = min(v.as_tuple().exponent for v in values)
    total = 0
    for value in values:
        sign, digits, exp = value.as_tuple()
        coefficient = int(''.join(map(str, digits)))
        total += (-1 if sign else 1) * coefficient * 10 ** (exp - exponent)
    sign = int(total < 0)
    digits = tuple(int(c) for c in str(abs(total)))
    return Decimal((sign, digits, exponent))


def _total(values):
    values = tuple(values)
    return Total(_sum(v for v in values if v is not None), all(v is not None for v in values))


def _validate_filter(f):
    if type(f) is not ExportFilter:
        raise ValueError('invalid export filter')
    for v in (f.start, f.end):
        if v is not None and type(v) is not date:
            raise ValueError('invalid filter date')
    if f.start and f.end and f.start > f.end:
        raise ValueError('invalid date range')
    for name in ('brand', 'category', 'country'):
        v = getattr(f, name)
        if v is not None:
            _text(v, name)
    if f.country is not None and not re.fullmatch(r'[A-Z]{2}', f.country):
        raise ValueError('invalid country filter')


def _matches(r, f):
    return ((f.start is None or r.date >= f.start) and (f.end is None or r.date <= f.end)
            and all(getattr(f, name) is None or getattr(r, name) == getattr(f, name)
                    for name in ('brand', 'category', 'country')))


def monthly_report(records, export_filter=None):
    """Return (YYYY-MM, direction) rows; validate the entire input before filtering.

    Export invoices with differing filter dimensions/dates are rejected because
    filtering part of an invoice cannot justify counting the full invoice value.
    Import invoice categories may differ; no allocation by category is implied.
    """
    if export_filter is None:
        export_filter = ExportFilter()
    _validate_filter(export_filter)
    records = tuple(records)
    invoices, declarations = {}, set()
    for r in records:
        _validate_record(r)
        dk = (r.direction, r.declaration_id)
        if dk in declarations:
            raise ValueError('duplicate declaration')
        declarations.add(dk)
        ik = (r.direction, r.invoice_id)
        signature = (r.date.year, r.date.month, r.currency, r.basis, r.amount)
        if r.direction == 'export':
            signature += (r.date, r.brand, r.category, r.country)
        if ik in invoices and invoices[ik] != signature:
            raise ValueError('inconsistent invoice or ambiguous export filtering')
        invoices[ik] = signature
    groups = {}
    for r in records:
        if r.direction == 'export' and not _matches(r, export_filter):
            continue
        groups.setdefault((r.date.isoformat()[:7], r.direction), []).append(r)
    result = {}
    for key, rows in groups.items():
        amounts, seen = {}, set()
        for r in rows:
            if r.invoice_id not in seen:
                seen.add(r.invoice_id)
                amounts.setdefault((r.currency, r.basis), []).append(r.amount)
        result[key] = MonthlyRow({label: _total(v) for label, v in amounts.items()},
                                 _total(r.net_kg for r in rows),
                                 tuple(Entry(r, not bool(r.scan_link and r.scan_link.strip())) for r in rows))
    return result


def compare_amounts(left: MonthlyRow, right: MonthlyRow, left_label, right_label):
    """Return left minus right only for matching, complete currency/basis totals."""
    if type(left) is not MonthlyRow or type(right) is not MonthlyRow:
        raise ValueError('expected MonthlyRow')
    if type(left.amounts) is not dict or type(right.amounts) is not dict:
        raise ValueError('invalid amounts')
    if (any(type(label) is not tuple or len(label) != 2
            or any(type(component) is not str for component in label)
            for label in (left_label, right_label))
            or left_label != right_label or left_label not in left.amounts or right_label not in right.amounts):
        raise ValueError('amount labels differ or are missing')
    a, b = left.amounts[left_label], right.amounts[right_label]
    if type(a) is not Total or type(b) is not Total:
        raise ValueError('invalid amount total')
    if not a.complete or not b.complete:
        raise ValueError('incomplete amounts are not comparable')
    return _sum((a.known_total, b.known_total.copy_negate()))
