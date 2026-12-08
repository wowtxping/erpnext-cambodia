"""Offline shared-import-usage UOW contract, NOT a Frappe/DB adapter.

No production adapter exists and this module is not wired to any controller. The
capabilities below are promises made by a trusted adapter, not facts Python can
verify. A dishonest or incorrect store makes this unsafe. Existing guards must
remain. See TRANSACTION_ADAPTER_DESIGN.md for blocking schema/policy decisions.

The store's transaction() owns one real transaction and commits on normal exit,
rolls back and never suppresses *any* exceptional exit, and raises if commit is not known to
succeed. locked_snapshot() authenticates the active server session (not command
fields), checks current reviewer/action/source and company permissions on EVERY
call including replay, resolves immutable resource identities, locks the entire
scope in global order including absent-key sentinels, and then reads fresh state.
All writers must use this same scheme. Scope expansion must abort and restart.
It must prove full cross-brand history, exact units and a non-overlapping baseline
partition; a mere date or caller flag is not evidence. It supplies an immutable
snapshot from authoritative records, including the owned economic source and
reviewer. It handles stable, globally unique key scope and database-enforced
uniqueness for both keys and economic sources. stage() atomically stages the
transition, evidence, authenticated reviewer/server timestamp, receipt, source
link and key/result in the SAME transaction; it must validate persistence scale
and all domain-specific lifecycle/evidence requirements. No external side effects.
The source_id must identify one immutable, complete semantic payload, including
company, pool, source line, quantity, units and evidence. If the source can be
edited or its identity is not stable, the store MUST refuse the operation. The
key is scoped globally to this operation and stores that immutable identity and
committed result. This deliberately does not choose a real-world identity or
fingerprint scheme: the current schema cannot establish this prerequisite.

A commit exception is ambiguous: return unavailable, and a later retry with the
same key must resolve the committed result. The caller must not use a new key.
Neither a fake store nor capability declarations prove these obligations. A
nonconforming adapter may persist changes despite failure; this service cannot
guarantee rollback or determine commit state without a trusted adapter.
"""
from dataclasses import dataclass

from . import Baseline, ImportReceipt, LedgerReversal, Permit, reconcile_imports

REQUIRED_CAPABILITIES = frozenset({
    'server_auth_and_authorization', 'ordered_locks_and_fresh_reads',
    'complete_partitioned_history', 'owned_source_and_pool',
    'atomic_commit_and_rollback', 'unique_key_and_source',
    'exact_storage_and_lifecycle',
})


@dataclass(frozen=True)
class Command:
    # Key is globally unique across the operation; source is the entire semantic
    # client payload. Quantity, actor, company, evidence, scope are server-derived.
    key: str
    source_id: str


@dataclass(frozen=True)
class Snapshot:
    authorized: bool
    reviewer: str
    company: str
    source_id: str
    source_owned: bool
    receipt: ImportReceipt
    permit: Permit
    ledger: tuple
    history_partition_proven: bool
    # prior is (source_id, opaque committed result id), globally scoped by key.
    prior: tuple | None
    source_consumed: bool


@dataclass(frozen=True)
class Outcome:
    status: str
    result_id: str | None = None


class _Stop(Exception):
    def __init__(self, status):
        self.status = status


def _identity(value):
    return type(value) is str and bool(value) and value == value.strip()


def _ledger_text_is_safe(event):
    fields = {
        Baseline: ('id', 'permit_id', 'confirmer', 'confirmed_at', 'evidence'),
        ImportReceipt: ('id', 'permit_id', 'brand', 'currency'),
        LedgerReversal: ('id', 'target_id', 'confirmer', 'confirmed_at', 'evidence'),
    }.get(type(event))
    return fields is not None and all(_identity(getattr(event, field)) for field in fields)


def confirm_usage(command, store):
    """Return committed/denied/conflict/unavailable; never an authorization token.

    Store failures, including commit ambiguity, are unavailable, not success.
    The returned result is emitted only after the UOW context has exited normally.
    """
    if type(command) is not Command or not _identity(command.key) or not _identity(command.source_id):
        return Outcome('denied')
    try:
        if store is None or not REQUIRED_CAPABILITIES.issubset(store.capabilities):
            return Outcome('unavailable')
        completed = False
        with store.transaction() as tx:
            snap = tx.locked_snapshot(command)
            if (type(snap) is not Snapshot or snap.authorized is not True
                    or snap.source_owned is not True or not _identity(snap.reviewer)
                    or not _identity(snap.company) or not _identity(snap.source_id)
                    or snap.source_id != command.source_id):
                raise _Stop('denied')
            if snap.prior is not None:
                if (type(snap.prior) is not tuple or len(snap.prior) != 2
                        or not _identity(snap.prior[0]) or not _identity(snap.prior[1])):
                    raise _Stop('unavailable')
                if snap.prior[0] != command.source_id:
                    raise _Stop('conflict')
                result = snap.prior[1]
            else:
                if snap.source_consumed is not False:
                    raise _Stop('conflict')
                if (snap.history_partition_proven is not True or type(snap.ledger) is not tuple
                        or type(snap.receipt) is not ImportReceipt or type(snap.permit) is not Permit
                        or not _identity(snap.receipt.id) or not _identity(snap.receipt.permit_id)
                        or not _identity(snap.permit.id)
                        or not _identity(snap.permit.category) or not _identity(snap.permit.unit)
                        or (snap.permit.panel_type is not None and not _identity(snap.permit.panel_type))
                        or not _ledger_text_is_safe(snap.receipt)
                        or not all(_ledger_text_is_safe(event) for event in snap.ledger)
                        or snap.receipt.id != command.source_id
                        or snap.receipt.permit_id != snap.permit.id):
                    raise _Stop('denied')
                try:
                    remaining = reconcile_imports(snap.ledger + (snap.receipt,), (snap.permit,)).remaining[snap.permit.id]
                except (ValueError, KeyError, TypeError):
                    raise _Stop('denied') from None
                if remaining is None:
                    raise _Stop('denied')
                result = tx.stage(command, snap)
                if not _identity(result):
                    raise _Stop('unavailable')
            completed = True
        if not completed or not _identity(result):
            return Outcome('unavailable')
        return Outcome('committed', result)
    except _Stop as exc:
        return Outcome(exc.status)
    except Exception:
        return Outcome('unavailable')
