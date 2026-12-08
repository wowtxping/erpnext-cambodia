import sys
import threading
import unittest
from dataclasses import replace
from decimal import Decimal as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'apps' / 'knitwear_shipping'))
from knitwear_shipping import domain as d
from knitwear_shipping.domain import transaction_service as s


class FakeStore:
    """Serialized in-memory model, not a DB or evidence of DB guarantees."""
    capabilities = s.REQUIRED_CAPABILITIES

    def __init__(self):
        self.lock = threading.Lock()
        self.ledger = (d.Baseline('baseline-1', 'pool', D('0'), 'reviewer', '2026-01-01T00:00:00Z', 'evidence'),)
        self.permit = d.Permit('pool', 'YARN', 'KG', D('100'))
        self.sources = {
            'a': d.ImportReceipt('a', 'pool', 'A', D('60'), D('60'), D('1'), 'USD'),
            'b': d.ImportReceipt('b', 'pool', 'B', D('60'), D('60'), D('1'), 'USD'),
        }
        self.results = {}
        self.consumed = set()
        self.authorized = True
        self.coverage = True
        self.owner_ok = True
        self.fail_commit = False
        self.fail_after_commit = False
        self.fail_stage = False
        self.calls = []

    def transaction(self):
        return FakeTransaction(self)


class FakeTransaction:
    def __init__(self, store):
        self.store = store
        self.pending = None

    def __enter__(self):
        self.store.lock.acquire()
        return self

    def __exit__(self, typ, value, tb):
        try:
            if typ is None and self.pending:
                if self.store.fail_commit:
                    raise RuntimeError('commit failure')
                key, source, receipt = self.pending
                self.store.ledger += (receipt,)
                self.store.consumed.add(source)
                self.store.results[key] = (source, 'result-' + source)
                if self.store.fail_after_commit:
                    raise RuntimeError('response lost after commit')
        finally:
            self.store.lock.release()
        return False

    def locked_snapshot(self, command):
        st = self.store
        st.calls.append('lock_and_fresh_read')
        return s.Snapshot(
            authorized=st.authorized, reviewer='server-reviewer', company='company',
            source_id=command.source_id, source_owned=st.owner_ok,
            receipt=st.sources[command.source_id], permit=st.permit,
            ledger=st.ledger, history_partition_proven=st.coverage,
            prior=st.results.get(command.key), source_consumed=command.source_id in st.consumed,
        )

    def stage(self, command, snapshot):
        self.store.calls.append('stage')
        self.pending = (command.key, command.source_id, snapshot.receipt)
        if self.store.fail_stage:
            raise RuntimeError('stage failure')
        return 'result-' + command.source_id


class TransactionServiceTests(unittest.TestCase):
    def test_command_rejects_string_subclasses_without_calling_overrides(self):
        class Spoof(str):
            def strip(self, chars=None):
                raise AssertionError('strip override invoked')
            def __eq__(self, other):
                raise AssertionError('equality override invoked')
            def __hash__(self):
                raise AssertionError('hash override invoked')

        for command in (s.Command(Spoof('k'), 'a'), s.Command('k', Spoof('a'))):
            with self.subTest(field=type(command.key).__name__):
                store = FakeStore()
                self.assertEqual(s.confirm_usage(command, store).status, 'denied')
                self.assertEqual(store.calls, [])

    def test_snapshot_source_and_permit_identifiers_reject_string_subclasses(self):
        class Spoof(str):
            def __eq__(self, other):
                raise AssertionError('equality override invoked')
            def __hash__(self):
                raise AssertionError('hash override invoked')
            def strip(self, chars=None):
                raise AssertionError('strip override invoked')

        for field in ('source_id', 'receipt_id', 'receipt_permit', 'permit_id'):
            with self.subTest(field=field):
                store = FakeStore()
                class Transaction(FakeTransaction):
                    def locked_snapshot(self, command):
                        snap = super().locked_snapshot(command)
                        if field == 'source_id':
                            return replace(snap, source_id=Spoof('a'))
                        if field == 'receipt_id':
                            return replace(snap, receipt=replace(snap.receipt, id=Spoof('a')))
                        if field == 'receipt_permit':
                            return replace(snap, receipt=replace(snap.receipt, permit_id=Spoof('pool')))
                        return replace(snap, permit=replace(snap.permit, id=Spoof('pool')))
                store.transaction = lambda: Transaction(store)
                self.assertEqual(s.confirm_usage(s.Command('k', 'a'), store).status, 'denied')
                self.assertNotIn('stage', store.calls)

    def test_ledger_identifiers_reject_string_subclasses_before_reconciliation(self):
        class Spoof(str):
            def strip(self, chars=None):
                return self
            def __hash__(self):
                return str.__hash__(self)
            def __eq__(self, other):
                return True

        for field in ('id', 'permit_id', 'confirmer', 'confirmed_at', 'evidence'):
            with self.subTest(field=field):
                store = FakeStore()
                baseline = store.ledger[0]
                store.ledger = (replace(baseline, **{field: Spoof(getattr(baseline, field))}),)
                self.assertEqual(s.confirm_usage(s.Command('k', 'a'), store).status, 'denied')
                self.assertNotIn('stage', store.calls)

    def test_suppressed_stop_never_reports_committed(self):
        store = FakeStore()
        class SuppressingTransaction(FakeTransaction):
            def stage(self, command, snapshot):
                super().stage(command, snapshot)
                return ''
            def __exit__(self, typ, value, tb):
                super().__exit__(typ, value, tb)
                return True
        store.transaction = lambda: SuppressingTransaction(store)
        result = s.confirm_usage(s.Command('k', 'a'), store)
        self.assertEqual(result.status, 'unavailable')
        self.assertIsNone(result.result_id)

    def test_unavailable_store_fails_closed(self):
        self.assertEqual(s.confirm_usage(s.Command('k', 'a'), None).status, 'unavailable')

    def test_known_zero_success_and_replay(self):
        store = FakeStore()
        command = s.Command('k', 'a')
        first = s.confirm_usage(command, store)
        second = s.confirm_usage(command, store)
        self.assertEqual((first.status, first.result_id), ('committed', 'result-a'))
        self.assertEqual(second, first)
        self.assertEqual(len(store.ledger), 2)
        self.assertEqual(store.calls.count('stage'), 1)

    def test_unknown_history_and_unproven_partition_never_stage(self):
        for ledger, coverage in [((), True), (FakeStore().ledger, False)]:
            store = FakeStore()
            store.ledger, store.coverage = ledger, coverage
            self.assertEqual(s.confirm_usage(s.Command('k', 'a'), store).status, 'denied')
            self.assertNotIn('stage', store.calls)

    def test_unauthorized_owner_and_capabilities_denied(self):
        for attr, value in [('authorized', False), ('owner_ok', False), ('capabilities', frozenset())]:
            store = FakeStore()
            setattr(store, attr, value)
            self.assertNotEqual(s.confirm_usage(s.Command('k', 'a'), store).status, 'committed')
            self.assertNotIn('stage', store.calls)

    def test_idempotency_conflict_and_unique_source(self):
        store = FakeStore()
        self.assertEqual(s.confirm_usage(s.Command('k', 'a'), store).status, 'committed')
        self.assertEqual(s.confirm_usage(s.Command('k', 'b'), store).status, 'conflict')
        self.assertEqual(s.confirm_usage(s.Command('other', 'a'), store).status, 'conflict')
        self.assertEqual(len(store.ledger), 2)

    def test_commit_error_leaves_model_unchanged_and_retry(self):
        store = FakeStore()
        store.fail_commit = True
        self.assertEqual(s.confirm_usage(s.Command('k', 'a'), store).status, 'unavailable')
        self.assertEqual(len(store.ledger), 1)
        self.assertFalse(store.results)
        store.fail_commit = False
        self.assertEqual(s.confirm_usage(s.Command('k', 'a'), store).status, 'committed')

    def test_replay_requires_current_authorization(self):
        store = FakeStore()
        cmd = s.Command('k', 'a')
        self.assertEqual(s.confirm_usage(cmd, store).status, 'committed')
        store.authorized = False
        self.assertEqual(s.confirm_usage(cmd, store).status, 'denied')

    def test_lost_commit_response_resolves_by_same_key(self):
        store = FakeStore()
        store.fail_after_commit = True
        cmd = s.Command('k', 'a')
        self.assertEqual(s.confirm_usage(cmd, store).status, 'unavailable')
        store.fail_after_commit = False
        self.assertEqual(s.confirm_usage(cmd, store).status, 'committed')
        self.assertEqual(len(store.ledger), 2)
        self.assertEqual(store.calls.count('stage'), 1)

    def test_failed_stage_rolls_back_model(self):
        store = FakeStore()
        store.fail_stage = True
        self.assertEqual(s.confirm_usage(s.Command('k', 'a'), store).status, 'unavailable')
        self.assertEqual(len(store.ledger), 1)
        self.assertFalse(store.results)

    def test_reversed_baseline_is_unknown(self):
        store = FakeStore()
        store.ledger += (d.LedgerReversal('r', 'baseline-1', 'reviewer', '2026-01-02T00:00:00Z', 'reason'),)
        self.assertEqual(s.confirm_usage(s.Command('k', 'a'), store).status, 'denied')
        self.assertNotIn('stage', store.calls)

    def test_invalid_source_or_reviewer_cannot_be_supplied_in_command(self):
        with self.assertRaises(TypeError):
            s.Command('k', 'a', reviewer='forged')
        store = FakeStore()
        store.sources['a'] = replace(store.sources['a'], permit_id='foreign')
        self.assertEqual(s.confirm_usage(s.Command('k', 'a'), store).status, 'denied')
        self.assertNotIn('stage', store.calls)

    def test_concurrent_identical_requests_stage_only_once_in_model(self):
        store = FakeStore()
        barrier = threading.Barrier(2)
        outcomes = []
        def worker():
            barrier.wait()
            outcomes.append(s.confirm_usage(s.Command('same', 'a'), store))
        threads = [threading.Thread(target=worker) for _ in range(2)]
        for t in threads: t.start()
        for t in threads: t.join(timeout=2)
        self.assertTrue(all(not t.is_alive() for t in threads))
        self.assertEqual(outcomes, [s.Outcome('committed', 'result-a')] * 2)
        self.assertEqual(store.calls.count('stage'), 1)

    def test_exact_shared_pool_boundary_in_model(self):
        store = FakeStore()
        store.sources['b'] = replace(store.sources['b'], quantity=D('40'))
        self.assertEqual(s.confirm_usage(s.Command('k1', 'a'), store).status, 'committed')
        self.assertEqual(s.confirm_usage(s.Command('k2', 'b'), store).status, 'committed')
        self.assertEqual(len(store.ledger), 3)

    def test_two_brands_compete_for_one_shared_pool_in_model(self):
        store = FakeStore()
        barrier = threading.Barrier(2)
        results = []
        def worker(source):
            barrier.wait()
            results.append(s.confirm_usage(s.Command(source, source), store).status)
        threads = [threading.Thread(target=worker, args=(x,)) for x in ('a', 'b')]
        for t in threads: t.start()
        for t in threads: t.join(timeout=2)
        self.assertTrue(all(not t.is_alive() for t in threads))
        self.assertCountEqual(results, ['committed', 'denied'])
        self.assertEqual(len(store.ledger), 2)


if __name__ == '__main__':
    unittest.main()
