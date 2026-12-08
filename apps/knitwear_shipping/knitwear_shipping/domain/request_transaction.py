"""Offline request-owned transaction experiment; not a Frappe adapter.

The server, never a remote caller, must construct the service with a fixed
provider for the current request's trusted UOW. The provider resolves the active
server session and current permissions on every call, including replay. Commands
contain only a key and source identifier: actor, ownership, company, evidence,
quantity and permit come from locked server records, never client-supplied data.
The source identity must bind an immutable complete economic payload; if that
cannot be proven the adapter must refuse. Locks must cover absent keys, all
writers and all brands sharing the pool, with fresh reads after lock acquisition.
The UOW must prove complete, non-overlapping baseline coverage, unique key and
source identities, exact storage and all lifecycle requirements, and atomically
stage the event, evidence, source link and idempotency result in the same outer
transaction. Capability declarations are promises, not evidence of any of this.

No commit or rollback is done here; the request owner must let every exception
escape and roll back all its work. A staged result (including a replay) is not
proof of commit; after a lost response the result is unknown until separately
queried by an authorized process using the same key. No query API is provided.
A fake cannot establish persistence, isolation, authentication, or rollback.
Keep all submission guards closed. There is no Frappe integration or endpoint.
"""
from . import ImportReceipt, Permit, reconcile_imports
from .transaction_service import Command, Outcome, Snapshot, _identity, _ledger_text_is_safe

# Declarations are adapter promises, not evidence that they hold.
REQUIRED_CAPABILITIES = frozenset({
    'active_server_session_and_current_authorization', 'request_owned_transaction',
    'ordered_locks_fresh_complete_cross_brand_history', 'immutable_owned_source',
    'verified_nonoverlapping_baseline', 'atomic_stage_and_outer_rollback',
    'unique_key_and_source', 'exact_storage_and_lifecycle',
})


class Denied(Exception):
    """Validation failed; allow this to escape the request for rollback."""


class Conflict(Exception):
    """Idempotency key or economic source already used differently."""


class RequestService:
    def __init__(self, provider):
        self._provider = provider

    def stage_usage(self, command):
        if type(command) is not Command or not _identity(command.key) or not _identity(command.source_id):
            raise Denied('invalid command')
        tx = self._provider()
        capabilities = getattr(tx, 'capabilities', None)
        if type(capabilities) is not frozenset or not REQUIRED_CAPABILITIES.issubset(capabilities):
            raise Denied('unsupported request unit of work')
        snapshot = tx.locked_snapshot(command)
        if (type(snapshot) is not Snapshot or snapshot.authorized is not True
                or snapshot.source_owned is not True or not _identity(snapshot.reviewer)
                or not _identity(snapshot.company) or not _identity(snapshot.source_id)
                or snapshot.source_id != command.source_id):
            raise Denied('unauthorized source')
        if snapshot.prior is not None:
            if (type(snapshot.prior) is not tuple or len(snapshot.prior) != 2
                    or not all(_identity(x) for x in snapshot.prior)):
                raise Denied('invalid idempotency record')
            if snapshot.prior[0] != command.source_id:
                raise Conflict('idempotency key reused')
            return Outcome('staged', snapshot.prior[1])
        if snapshot.source_consumed is not False:
            raise Conflict('source already consumed or unknown')
        if (snapshot.history_partition_proven is not True
                or type(snapshot.ledger) is not tuple
                or type(snapshot.receipt) is not ImportReceipt or type(snapshot.permit) is not Permit
                or not _identity(snapshot.permit.id) or not _identity(snapshot.permit.category)
                or not _identity(snapshot.permit.unit)
                or (snapshot.permit.panel_type is not None and not _identity(snapshot.permit.panel_type))
                or not _ledger_text_is_safe(snapshot.receipt)
                or not all(_ledger_text_is_safe(e) for e in snapshot.ledger)
                or snapshot.receipt.id != command.source_id
                or snapshot.receipt.permit_id != snapshot.permit.id):
            raise Denied('untrusted snapshot')
        try:
            remaining = reconcile_imports(snapshot.ledger + (snapshot.receipt,), (snapshot.permit,)).remaining[snapshot.permit.id]
        except (ValueError, KeyError, TypeError) as exc:
            raise Denied('invalid ledger') from exc
        if remaining is None:
            raise Denied('unknown baseline')
        result = tx.stage(command, snapshot)
        if not _identity(result):
            raise Denied('invalid staged result')
        return Outcome('staged', result)
