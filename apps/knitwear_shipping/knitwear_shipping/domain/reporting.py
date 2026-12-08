"""Offline read-only previews of supplied synthetic events, not operational reports.

No database, submission, provenance verification, allocation, or Frappe integration.
The supplied opening baselines exclude all events in the respective stream. A
missing or reversed baseline is unknown, not zero. Results do not prove that the
provided streams are complete, authentic, or suitable for operational decisions.
"""
from . import (Baseline, LedgerReversal, OpaExport, OpaExportBaseline, WeightBaseline,
               WeightInflow, WeightUse, ZERO, _exact_arithmetic, reconcile_imports,
               reconcile_opa_exports, reconcile_weights)


def _active_events(ledger):
    active = {}
    for event in ledger:
        if isinstance(event, LedgerReversal):
            del active[event.target_id]
        else:
            active[event.id] = event
    return active.values()


def _active_baselines(ledger, baseline_type, key, value):
    active, ids = {}, {}
    for event in ledger:
        if isinstance(event, baseline_type):
            k = key(event)
            active[k] = value(event)
            ids[event.id] = k
        elif isinstance(event, LedgerReversal) and event.target_id in ids:
            del active[ids.pop(event.target_id)]
    return active


@_exact_arithmetic
def preview(import_permits, import_ledger, weight_ledger, opa_export_permits, opa_export_ledger):
    """Preview supplied domain streams; all ledgers must be immutable tuples."""
    permits = tuple(import_permits)
    summary = reconcile_imports(import_ledger, permits)
    baselines = _active_baselines(import_ledger, Baseline, lambda e: e.permit_id, lambda e: e.used)
    imports = {
        p.id: {'category': p.category, 'unit': p.unit, 'panel_type': p.panel_type,
               'approved': p.approved_quantity, 'baseline': baselines.get(p.id),
               'consumed': ZERO, 'remaining': summary.remaining[p.id], 'brands': {}}
        for p in permits
    }
    for (pid, brand, currency), (quantity, kg, amount) in summary.by_brand.items():
        row = imports[pid]['brands'].setdefault(brand, {'quantity': ZERO, 'net_kg': ZERO, 'amounts': {}})
        imports[pid]['consumed'] += quantity
        row['quantity'] += quantity
        row['net_kg'] += kg
        row['amounts'][currency] = amount
    weight_remaining = reconcile_weights(weight_ledger)
    weights = {key: {'unit': 'KG', 'baseline_kg': None, 'inflow_kg': ZERO,
                     'use_kg': ZERO, 'remaining_kg': balance}
               for key, balance in weight_remaining.items()}
    for event in _active_events(weight_ledger):
        row = weights[(event.brand, event.category)]
        if isinstance(event, WeightBaseline):
            row['baseline_kg'] = event.net_kg
        elif isinstance(event, WeightInflow):
            row['inflow_kg'] += event.net_kg
        elif isinstance(event, WeightUse):
            row['use_kg'] += event.net_kg

    export_permits = tuple(opa_export_permits)
    export_remaining = reconcile_opa_exports(opa_export_ledger, export_permits)
    exports = {p.id: {'unit': 'PCS', 'approved': p.approved_pcs, 'baseline': None,
                      'consumed': ZERO, 'remaining': export_remaining[p.id]}
               for p in export_permits}
    for event in _active_events(opa_export_ledger):
        row = exports[event.permit_id]
        if isinstance(event, OpaExportBaseline):
            row['baseline'] = event.used_pcs
        elif isinstance(event, OpaExport):
            row['consumed'] += event.finished_pcs
    return {'imports': imports, 'weights': weights, 'opa_exports': exports}
