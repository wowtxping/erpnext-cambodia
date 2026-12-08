"""Offline synthetic display models; NOT a Frappe endpoint or an ACL check.

Caller owns authorization, completeness and provenance. Text is untrusted plain
text: consumers MUST use text-only rendering, never HTML or URL attributes.
No storage, framework access or live records are involved.
"""
from . import _exact_arithmetic
from .permit_alerts import expiry_alert, sort_by_usage, usage_alert


@_exact_arithmetic
def permits_view(opa, master, today):
    """Classify and sort separately; baseline excludes consumed events."""
    def build(rows):
        enriched = []
        for row in rows:
            usage = usage_alert(row['approved'], row['baseline'], row['consumed'])
            expiry = expiry_alert(row['expiry'], today)
            approved, baseline, consumed = row['approved'], row['baseline'], row['consumed']
            total_used = baseline + consumed if baseline is not None and consumed is not None else None
            remaining = approved - total_used if approved is not None and total_used is not None else None
            enriched.append(({'name': row['name'], 'usage_rate': usage.rate,
                              'unit': row.get('unit'), 'approved': approved, 'baseline': baseline,
                              'consumed': consumed, 'total_used': total_used, 'remaining': remaining,
                              'usage_color': usage.color, 'expiry': row['expiry'],
                              'expiry_status': expiry.status, 'expiry_color': expiry.color}, usage))
        return [item[0] for item in sort_by_usage(enriched, key=lambda item: item[1])]
    return {'opa': build(opa), 'master': build(master)}


def overview_view(summary):
    """Project reporting.preview pools without assuming unknown balances are zero."""
    result = {}
    for group in ('imports', 'opa_exports'):
        result[group] = []
        for name, row in sorted(summary[group].items()):
            remaining = row['remaining']
            result[group].append({'name': name, 'unit': row['unit'],
                                  'approved': row['approved'], 'remaining': remaining,
                                  'remaining_status': 'unknown' if remaining is None else 'known'})
    result['weights'] = []
    for (brand, category), row in sorted(summary['weights'].items()):
        remaining = row['remaining_kg']
        result['weights'].append({'brand': brand, 'category': category, 'unit': 'KG',
                                  'remaining': remaining,
                                  'remaining_status': 'unknown' if remaining is None else 'known'})
    return result


def _display_total(total):
    return {'value': total.known_total if total.complete else None,
            'status': 'complete' if total.complete else 'incomplete'}


def documents_view(monthly_rows):
    """Project monthly rows; entry amounts are whole-invoice, not additive.

    Multiple declarations may repeat an invoice amount. Grouped totals supplied by
    monthly_comparison count it once. Scan URL text is never exposed.
    """
    result = []
    for (month, direction), row in sorted(monthly_rows.items()):
        amounts = []
        for (currency, basis), total in sorted(row.amounts.items()):
            amounts.append({'currency': currency, 'basis': basis, **_display_total(total)})
        entries = []
        for entry in row.entries:
            r = entry.record
            entries.append({'date': r.date, 'invoice_id': r.invoice_id,
                            'declaration_id': r.declaration_id, 'brand': r.brand,
                            'category': r.category, 'country': r.country,
                            'invoice_amount': r.amount, 'invoice_currency': r.currency,
                            'invoice_basis': r.basis,
                            'amount_scope': 'invoice_total_not_additive_by_declaration',
                            'net_kg': r.net_kg,
                            'scan_status': 'missing' if entry.scan_missing else 'unverified'})
        result.append({'month': month, 'direction': direction, 'amounts': amounts,
                       'net_kg': _display_total(row.net_kg), 'entries': entries})
    return result
