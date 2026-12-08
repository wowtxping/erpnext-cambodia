"""Offline permit alerts for already-scoped, confirmed shared permit quantities.

The caller must select the applicable 100% pure cashmere yarn records, aggregate
confirmed usage across brands once per permit, and supply the current calendar date
in Asia/Bangkok. These calculations do not verify completeness or provenance.
"""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from fractions import Fraction


@dataclass(frozen=True)
class UsageAlert:
    # Exact fraction, not a rounded percentage; None means unknown.
    rate: Fraction | None
    color: str


@dataclass(frozen=True)
class ExpiryAlert:
    status: str
    color: str


def _quantity(value):
    if value is None:
        return None
    if type(value) is int:
        pass
    elif isinstance(value, Decimal) and value.is_finite():
        pass
    else:
        raise ValueError('quantity must be a finite Decimal, integer, or None')
    result = Fraction(value)
    if result < 0:
        raise ValueError('quantity must be nonnegative')
    return result


def usage_alert(approved, baseline, consumed):
    """Compute from one shared approval and confirmed aggregate consumption.

    Baseline excludes consumed events. None denotes unavailable/incomplete data;
    an explicit zero consumed means the caller knows the total is zero.
    """
    approved, baseline, consumed = map(_quantity, (approved, baseline, consumed))
    if approved is None or approved == 0 or baseline is None or consumed is None:
        return UsageAlert(None, 'unknown')
    rate = (baseline + consumed) / approved
    color = 'red' if rate >= Fraction(9, 10) else 'yellow' if rate >= Fraction(1, 2) else 'green'
    return UsageAlert(rate, color)


def expiry_alert(expiry, today):
    """Classify expiry against the caller's Asia/Bangkok calendar date."""
    if type(today) is not date or (expiry is not None and type(expiry) is not date):
        raise ValueError('today and expiry must be dates, with expiry optionally None')
    if expiry is None:
        return ExpiryAlert('unknown', 'unknown')
    days = (expiry - today).days
    if days < 0:
        return ExpiryAlert('expired', 'red')
    if days <= 45:
        return ExpiryAlert('expiring', 'red')
    return ExpiryAlert('valid', 'none')


def sort_by_usage(rows, *, key):
    """Stable descending confirmed rates, unknown last, for an OPA or master list.

    key returns the UsageAlert for each row. Caller chooses the list/group; this
    function does not combine permit quotas or split them into brand quotas.
    """
    def ordering(row):
        rate = key(row).rate
        return (rate is None, -rate if rate is not None else Fraction(0))

    return sorted(rows, key=ordering)
