"""Isolated calculation rules, not persistence, submission, or concurrency control.

Adapters must atomically lock, read, validate and persist events themselves. Baselines
are opening positions excluding all events in the supplied ledger, regardless of
when the baseline was entered. Money, panels, kilograms and finished pieces are
never converted into one another.
"""
from dataclasses import dataclass
from datetime import datetime
from decimal import Context, Decimal, DecimalException, Inexact, InvalidOperation, Rounded, localcontext
from functools import wraps

IMPORT_CATEGORIES = frozenset({'YARN', 'PURE CASHMERE YARN', 'MACHINERY', 'ACCESSORIES', 'OPA PANELS'})
UNITS = frozenset({'KG', 'PCS', 'PANELS'})
KNOWN_FIBRES = frozenset({'cashmere', 'wool', 'cotton', 'silk', 'linen', 'mohair',
                          'alpaca', 'angora', 'polyamide', 'nylon', 'viscose',
                          'polyester', 'elastane', 'acrylic'})
CURRENCIES = frozenset({'USD', 'EUR', 'GBP', 'CAD', 'CNY', 'HKD'})
COUNTRIES = {'US': 'US', 'UNITED STATES': 'US', 'USA': 'US', 'CA': 'CA',
             'CANADA': 'CA', 'GB': 'GB', 'UNITED KINGDOM': 'GB', 'CN': 'CN',
             'CHINA': 'CN', 'HK': 'HK', 'HONG KONG': 'HK'}
ZERO = Decimal(0)


def _id(value):
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError('invalid identity')


# Bound input representation and fail closed on any arithmetic rounding. The private
# context does not inherit caller precision, exponent limits, flags or traps.
MAX_DECIMAL_DIGITS = 256
MAX_DECIMAL_EXPONENT = 256
_EXACT_CONTEXT = Context(prec=1024, Emin=-999999, Emax=999999)
_EXACT_CONTEXT.traps[Inexact] = True
_EXACT_CONTEXT.traps[Rounded] = True


def _exact_arithmetic(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        try:
            with localcontext(_EXACT_CONTEXT):
                return fn(*args, **kwargs)
        except DecimalException as exc:
            raise ValueError('decimal arithmetic exceeds safe bounds') from exc
    return wrapped


def _number(value, positive=False):
    if type(value) is not Decimal or not value.is_finite() or value < 0 or (positive and not value):
        raise ValueError('expected finite nonnegative Decimal')
    parts = value.as_tuple()
    if (not isinstance(parts.exponent, int) or len(parts.digits) > MAX_DECIMAL_DIGITS
            or abs(parts.exponent) > MAX_DECIMAL_EXPONENT):
        raise ValueError('decimal representation exceeds safe bounds')


def _confirmation(event):
    _id(event.confirmer)
    _id(event.evidence)
    _id(event.confirmed_at)
    try:
        stamp = datetime.fromisoformat(event.confirmed_at.replace('Z', '+00:00'))
        if stamp.tzinfo is None or stamp.utcoffset() is None:
            raise ValueError
    except ValueError:
        raise ValueError('confirmation requires timezone-aware ISO timestamp') from None


def _quantity(value, unit, positive=False):
    _number(value, positive=positive)
    if unit in {'PCS', 'PANELS'} and value != value.to_integral_value():
        raise ValueError('piece and panel quantities must be whole')


def validate_export(destination, linked_material_categories):
    if not isinstance(destination, str) or destination.strip().upper() not in COUNTRIES:
        raise ValueError('unresolved destination')
    country = COUNTRIES[destination.strip().upper()]
    if not isinstance(linked_material_categories, (tuple, list)) or not linked_material_categories:
        raise ValueError('material origin unresolved')
    for category in linked_material_categories:
        if not isinstance(category, str) or category not in IMPORT_CATEGORIES:
            raise ValueError('material origin unresolved')
        if country in {'US', 'CA'} and category == 'OPA PANELS':
            raise ValueError('OPA material not permitted for this destination')
    return country


def classify_export(composition):
    try:
        return _classify_export(composition)
    except ValueError:
        return 'unknown'


@_exact_arithmetic
def _classify_export(composition):
    if not isinstance(composition, dict) or not composition:
        return 'unknown'
    try:
        if any(not isinstance(k, str) or not k.strip() for k in composition):
            return 'unknown'
        names = [k.strip().casefold() for k in composition]
        if len(set(names)) != len(names) or any(n not in KNOWN_FIBRES for n in names):
            return 'unknown'
        if any(isinstance(v, (float, bool)) for v in composition.values()):
            return 'unknown'
        values = [Decimal(v) for v in composition.values()]
        for value in values:
            _number(value)
        if sum(values) != 100:
            return 'unknown'
        return 'CASHMERE YARN' if sum(v for k, v in zip(names, values) if k == 'cashmere') == 100 else 'YARN'
    except (InvalidOperation, ValueError, TypeError):
        return 'unknown'


@dataclass(frozen=True)
class Permit:
    id: str
    category: str
    unit: str
    approved_quantity: Decimal
    panel_type: str | None = None


@dataclass(frozen=True)
class Baseline:
    id: str
    permit_id: str
    used: Decimal
    confirmer: str
    confirmed_at: str
    evidence: str


@dataclass(frozen=True)
class ImportReceipt:
    id: str
    permit_id: str
    brand: str
    quantity: Decimal
    net_kg: Decimal
    amount: Decimal
    currency: str


@dataclass(frozen=True)
class LedgerReversal:
    id: str
    target_id: str
    confirmer: str
    confirmed_at: str
    evidence: str


@dataclass(frozen=True)
class WeightBaseline:
    id: str
    brand: str
    category: str
    net_kg: Decimal
    confirmer: str
    confirmed_at: str
    evidence: str


@dataclass(frozen=True)
class WeightInflow:
    id: str
    brand: str
    category: str
    net_kg: Decimal
    confirmer: str
    confirmed_at: str
    evidence: str


@dataclass(frozen=True)
class WeightUse:
    id: str
    brand: str
    category: str
    net_kg: Decimal
    confirmer: str
    confirmed_at: str
    evidence: str


@dataclass(frozen=True)
class OpaExportPermit:
    id: str
    approved_pcs: Decimal


@dataclass(frozen=True)
class OpaExportBaseline:
    id: str
    permit_id: str
    used_pcs: Decimal
    confirmer: str
    confirmed_at: str
    evidence: str


@dataclass(frozen=True)
class OpaExport:
    id: str
    permit_id: str
    destination: str
    finished_pcs: Decimal
    materials: tuple[str, ...]


@dataclass(frozen=True)
class ImportSummary:
    remaining: dict
    by_brand: dict


def _events(ledger):
    if not isinstance(ledger, tuple):
        raise ValueError('ledger must be an immutable tuple')
    ids = set()
    for event in ledger:
        if not isinstance(event, (Baseline, ImportReceipt, LedgerReversal, WeightBaseline, WeightInflow, WeightUse, OpaExportBaseline, OpaExport)):
            raise ValueError('invalid event')
        _id(event.id)
        if event.id in ids:
            raise ValueError('duplicate event identity')
        ids.add(event.id)
        yield event


def _reverse(event, active):
    _id(event.target_id)
    _confirmation(event)
    if event.target_id not in active:
        raise ValueError('unknown or already reversed event')
    return active.pop(event.target_id)


def _permit_map(permits):
    ps = {}
    for p in permits:
        if not isinstance(p, Permit):
            raise ValueError('invalid import permit')
        _id(p.id)
        if (p.id in ps or not isinstance(p.category, str) or p.category not in IMPORT_CATEGORIES
                or not isinstance(p.unit, str) or p.unit not in UNITS):
            raise ValueError('invalid or duplicate import permit')
        _quantity(p.approved_quantity, p.unit)
        if p.category == 'OPA PANELS':
            _id(p.panel_type)
            if p.unit != 'PANELS':
                raise ValueError('OPA import permit must use panels')
        elif p.panel_type is not None or p.unit == 'PANELS':
            raise ValueError('invalid panel identity')
        ps[p.id] = p
    return ps


@_exact_arithmetic
def reconcile_imports(ledger, permits):
    """Return import quota remaining (None if historical use unknown) and receipt totals.

    Known receipt totals are bounded even without a baseline; this does not establish
    available quota. A baseline reversal restores unknown status until reconfirmed.
    """
    ps = _permit_map(permits)
    baselines, baseline_ids, active = {}, {}, {}
    used_by_permit = {pid: ZERO for pid in ps}
    for event in _events(ledger):
        affected_pid = None
        if isinstance(event, LedgerReversal):
            _id(event.target_id)
            if event.target_id in baseline_ids:
                _confirmation(event)
                affected_pid = baseline_ids.pop(event.target_id)
                del baselines[affected_pid]
            else:
                removed = _reverse(event, active)
                affected_pid = removed.permit_id
                used_by_permit[affected_pid] -= removed.quantity
        elif isinstance(event, Baseline):
            _id(event.permit_id)
            if event.permit_id not in ps or event.permit_id in baselines:
                raise ValueError('unknown permit or duplicate baseline')
            _quantity(event.used, ps[event.permit_id].unit)
            _confirmation(event)
            baselines[event.permit_id] = event.used
            baseline_ids[event.id] = event.permit_id
            affected_pid = event.permit_id
        elif isinstance(event, ImportReceipt):
            _id(event.permit_id)
            _id(event.brand)
            if (event.permit_id not in ps or not isinstance(event.currency, str)
                    or event.currency not in CURRENCIES):
                raise ValueError('unknown permit or currency')
            _quantity(event.quantity, ps[event.permit_id].unit, positive=True)
            _number(event.net_kg)
            _number(event.amount)
            active[event.id] = event
            affected_pid = event.permit_id
            used_by_permit[affected_pid] += event.quantity
        else:
            raise ValueError('wrong event type for import ledger')
        if affected_pid is not None:
            if used_by_permit[affected_pid] + baselines.get(affected_pid, ZERO) > ps[affected_pid].approved_quantity:
                raise ValueError('shared import permit exceeded')
    rows = {}
    for r in active.values():
        key = (r.permit_id, r.brand, r.currency)
        rows[key] = tuple(x + y for x, y in zip(rows.get(key, (ZERO, ZERO, ZERO)),
                                                 (r.quantity, r.net_kg, r.amount)))
    remaining = {
        pid: permit.approved_quantity - baselines[pid] - used_by_permit[pid] if pid in baselines else None
        for pid, permit in ps.items()
    }
    return ImportSummary(remaining, rows)


@_exact_arithmetic
def reconcile_weights(ledger):
    """Manual opening, inflows and uses per brand/category; never auto-sync or allocate lots."""
    baselines, baseline_ids, active, keys = {}, {}, {}, set()
    delta_by_key = {}
    for event in _events(ledger):
        affected_key = None
        if isinstance(event, LedgerReversal):
            _id(event.target_id)
            if event.target_id in baseline_ids:
                _confirmation(event)
                del baselines[baseline_ids.pop(event.target_id)]
            else:
                removed = _reverse(event, active)
                affected_key = (removed.brand, removed.category)
                delta_by_key[affected_key] = delta_by_key.get(affected_key, ZERO) + (
                    -removed.net_kg if isinstance(removed, WeightInflow) else removed.net_kg
                )
        elif isinstance(event, (WeightBaseline, WeightInflow, WeightUse)):
            _id(event.brand)
            if not isinstance(event.category, str) or event.category not in IMPORT_CATEGORIES:
                raise ValueError('unknown category')
            _number(event.net_kg, positive=not isinstance(event, WeightBaseline))
            _confirmation(event)
            key = (event.brand, event.category)
            keys.add(key)
            affected_key = key
            if isinstance(event, WeightBaseline):
                if key in baselines:
                    raise ValueError('duplicate weight baseline')
                baselines[key] = event.net_kg
                baseline_ids[event.id] = key
            else:
                active[event.id] = event
                delta_by_key[key] = delta_by_key.get(key, ZERO) + (
                    event.net_kg if isinstance(event, WeightInflow) else -event.net_kg
                )
        else:
            raise ValueError('wrong event type for weight ledger')
        if affected_key is not None and affected_key in baselines:
            if baselines[affected_key] + delta_by_key.get(affected_key, ZERO) < ZERO:
                raise ValueError('weight balance exceeded')
    return {key: (baselines[key] + delta_by_key.get(key, ZERO)) if key in baselines else None for key in keys}


@_exact_arithmetic
def reconcile_opa_exports(ledger, permits):
    """Count finished pieces against separate OPA export permits, never panel quantities."""
    ps = {}
    for permit in permits:
        if not isinstance(permit, OpaExportPermit):
            raise ValueError('invalid OPA export permit')
        _id(permit.id)
        _number(permit.approved_pcs)
        if permit.approved_pcs != permit.approved_pcs.to_integral_value() or permit.id in ps:
            raise ValueError('invalid or duplicate OPA export permit')
        ps[permit.id] = permit
    baselines, baseline_ids, active = {}, {}, {}
    used_by_permit = {pid: ZERO for pid in ps}
    for event in _events(ledger):
        affected_pid = None
        if isinstance(event, LedgerReversal):
            _id(event.target_id)
            if event.target_id in baseline_ids:
                _confirmation(event)
                affected_pid = baseline_ids.pop(event.target_id)
                del baselines[affected_pid]
            else:
                removed = _reverse(event, active)
                affected_pid = removed.permit_id
                used_by_permit[affected_pid] -= removed.finished_pcs
        elif isinstance(event, OpaExportBaseline):
            _id(event.permit_id)
            if event.permit_id not in ps or event.permit_id in baselines:
                raise ValueError('unknown permit or duplicate OPA export baseline')
            _number(event.used_pcs)
            if event.used_pcs != event.used_pcs.to_integral_value():
                raise ValueError('fractional baseline pieces')
            _confirmation(event)
            baselines[event.permit_id] = event.used_pcs
            baseline_ids[event.id] = event.permit_id
            affected_pid = event.permit_id
        elif isinstance(event, OpaExport):
            _id(event.permit_id)
            _number(event.finished_pcs, positive=True)
            if event.permit_id not in ps or event.finished_pcs != event.finished_pcs.to_integral_value():
                raise ValueError('unknown permit or fractional finished pieces')
            if not isinstance(event.materials, tuple):
                raise ValueError('immutable provenance required')
            validate_export(event.destination, event.materials)
            if 'OPA PANELS' not in event.materials:
                raise ValueError('OPA export requires actual OPA material link')
            active[event.id] = event
            affected_pid = event.permit_id
            used_by_permit[affected_pid] += event.finished_pcs
        else:
            raise ValueError('wrong event type for OPA export ledger')
        if affected_pid is not None:
            if used_by_permit[affected_pid] + baselines.get(affected_pid, ZERO) > ps[affected_pid].approved_pcs:
                raise ValueError('OPA export permit exceeded')
    return {
        pid: p.approved_pcs - baselines[pid] - used_by_permit[pid] if pid in baselines else None
        for pid, p in ps.items()
    }
