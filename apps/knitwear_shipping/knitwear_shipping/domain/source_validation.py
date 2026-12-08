"""Offline validation primitives only; not authorization or a database adapter."""
from dataclasses import dataclass
from decimal import Decimal
import re


@dataclass(frozen=True)
class TrustedCDCValues:
    """Server-supplied snapshots of authoritative CDC master values.

    These are not authenticated by this class. A trusted server adapter must
    load them from authoritative masters, never from a remote request, and must
    keep this helper and its registry argument off any remotely callable API.
    No database lookup or authorization is performed here.
    """
    units: frozenset[str]
    currencies: frozenset[str]
    categories: frozenset[str]

    def __post_init__(self):
        for values in (self.units, self.currencies, self.categories):
            if (type(values) is not frozenset or not values or any(
                    type(value) is not str or not value or value != value.strip()
                    for value in values)):
                raise ValueError('nonempty immutable sets of exact master values required')


def parse_decimal_wire(value, *, precision, scale):
    """Parse an unsigned ASCII decimal exactly under an explicit decimal(p,s) policy.

    This does not establish that any database field preserves the value.
    """
    if (type(precision) is not int or type(scale) is not int
            or not 1 <= precision <= 128 or not 0 <= scale <= precision):
        raise ValueError('invalid decimal policy')
    if (type(value) is not str or len(value) > 128
            or re.fullmatch(r'[0-9]+(?:\.[0-9]+)?', value) is None):
        raise ValueError('invalid decimal wire value')
    whole, _, fractional = value.partition('.')
    if len(whole.lstrip('0')) > precision - scale or len(fractional) > scale:
        raise ValueError('decimal outside precision or scale')
    return Decimal(value)


def validate_cdc_import_relationship(usage, permit, permit_line, source, source_line, *, trusted_values):
    """Check a CDC import's trusted, freshly resolved rows; not an authorization.

    Rows and authoritative master-validated values must come from a future trusted
    server adapter, never a request. Do not expose this helper or trusted_values
    directly to remote callers. This is a contract, not database integration.
    This does not verify authentication, lifecycle, numeric values, locks, history
    completeness, or pool identity. Permit brand does not partition a pool.
    """
    if type(trusted_values) is not TrustedCDCValues:
        raise ValueError('trusted CDC master values required')
    rows = (usage, permit, permit_line, source, source_line)
    if any(type(row) is not dict for row in rows):
        raise ValueError('trusted plain dictionaries required')
    fields = (
        ('doctype', 'company', 'brand', 'permit_type', 'permit', 'usage_scope',
         'permit_line_reference', 'import_document', 'source_line_reference',
         'uom', 'net_weight_uom', 'currency'),
        ('doctype', 'name', 'company'),
        ('doctype', 'name', 'parent', 'parenttype', 'parentfield', 'category',
         'uom', 'net_weight_uom', 'currency'),
        ('doctype', 'name', 'company', 'brand'),
        ('doctype', 'name', 'parent', 'parenttype', 'parentfield', 'category',
         'uom', 'net_weight_uom', 'currency'),
    )
    for row, required in zip(rows, fields):
        for key in required:
            value = row.get(key)
            if type(value) is not str or not value or value != value.strip():
                raise ValueError('missing or invalid relationship field: ' + key)
    checks = (
        usage['doctype'] == 'Shipping Permit Usage',
        permit['doctype'] == usage['permit_type'] == 'CDC Permit',
        usage['usage_scope'] == 'CDC Import',
        permit_line['doctype'] == 'CDC Permit Line',
        source['doctype'] == 'Shipping Import Document',
        source_line['doctype'] == 'Shipping Import Line',
        usage['permit'] == permit['name'] == permit_line['parent'],
        usage['permit_line_reference'] == permit_line['name'],
        permit_line['parenttype'] == permit['doctype'],
        permit_line['parentfield'] == 'lines',
        usage['import_document'] == source['name'] == source_line['parent'],
        usage['source_line_reference'] == source_line['name'],
        source_line['parenttype'] == source['doctype'],
        source_line['parentfield'] == 'lines',
        usage['company'] == permit['company'] == source['company'],
        usage['brand'] == source['brand'],
        permit_line['category'] == source_line['category'],
        permit_line['category'] in trusted_values.categories,
        usage['uom'] in trusted_values.units,
        usage['net_weight_uom'] in trusted_values.units,
        usage['currency'] in trusted_values.currencies,
        *(usage[k] == permit_line[k] == source_line[k]
          for k in ('uom', 'net_weight_uom', 'currency')),
    )
    if not all(checks):
        raise ValueError('inconsistent CDC import relationship')
