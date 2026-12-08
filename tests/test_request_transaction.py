import sys
import unittest
from dataclasses import replace
from decimal import Decimal as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'apps' / 'knitwear_shipping'))
from knitwear_shipping import domain as d
from knitwear_shipping.domain import transaction_service as old
from knitwear_shipping.domain import request_transaction as r


class FakeRequest:
    """Synthetic outer transaction; proves no database or Frappe properties."""
    capabilities = r.REQUIRED_CAPABILITIES
    def __init__(self):
        self.ledger = (d.Baseline('base', 'pool', D('0'), 'reviewer', '2026-01-01T00:00:00Z', 'evidence'),)
        self.permit = d.Permit('pool', 'YARN', 'KG', D('100'))
        self.sources = {'a': d.ImportReceipt('a', 'pool', 'A', D('60'), D('60'), D('1'), 'USD'),
                        'b': d.ImportReceipt('b', 'pool', 'B', D('60'), D('60'), D('1'), 'USD')}
        self.keys = {}
        self.used = set()
        self.pending = []
        self.authorized = True
        self.owned = True
        self.coverage = True
        self.fail_stage = False

    def locked_snapshot(self, command):
        return old.Snapshot(self.authorized, 'reviewer', 'company', command.source_id,
                            self.owned, self.sources[command.source_id], self.permit,
                            self.ledger + tuple(x[2] for x in self.pending), self.coverage,
                            self.keys.get(command.key) or next(((s, r) for k, s, _, r in self.pending if k == command.key), None),
                            command.source_id in self.used or any(s == command.source_id for _, s, _, _ in self.pending))

    def stage(self, command, snapshot):
        result = 'event-' + command.source_id
        self.pending.append((command.key, command.source_id, snapshot.receipt, result))
        if self.fail_stage:
            raise RuntimeError('synthetic stage failure')
        return result

    def commit(self):
        for key, source, receipt, result in self.pending:
            self.ledger += (receipt,)
            self.keys[key] = (source, result)
            self.used.add(source)
        self.pending.clear()

    def run(self, operation):
        try:
            result = operation()
            self.commit()
            return result
        except BaseException:
            self.rollback()
            raise

    def run_lost_response(self, operation):
        self.run(operation)
        raise RuntimeError('response lost')

    def query_committed(self, key):
        return self.keys.get(key)

    def rollback(self):
        self.pending.clear()


class RequestTests(unittest.TestCase):
    def test_decimal_subclass_cannot_hide_over_quota_receipt(self):
        class DeceptiveDecimal(D):
            def __radd__(self, other):
                return D('0')

        tx = FakeRequest()
        tx.sources['a'] = replace(tx.sources['a'], quantity=DeceptiveDecimal('1000'))
        with self.assertRaises(r.Denied):
            r.RequestService(lambda: tx).stage_usage(old.Command('k', 'a'))
        self.assertEqual(tx.pending, [])

    def test_stages_without_committing(self):
        from knitwear_shipping.domain import request_transaction as r
        tx = FakeRequest()
        service = r.RequestService(lambda: tx)
        result = service.stage_usage(old.Command('k', 'a'))
        self.assertEqual((result.status, result.result_id), ('staged', 'event-a'))
        self.assertEqual(len(tx.pending), 1)
        self.assertEqual(len(tx.ledger), 1)
        self.assertEqual(tx.keys, {})

    def test_lost_response_does_not_determine_commit_without_query(self):
        tx = FakeRequest()
        service = r.RequestService(lambda: tx)
        with self.assertRaisesRegex(RuntimeError, 'response lost'):
            tx.run_lost_response(lambda: service.stage_usage(old.Command('k', 'a')))
        self.assertEqual(tx.query_committed('k'), ('a', 'event-a'))
        self.assertEqual(service.stage_usage(old.Command('k', 'a')).status, 'staged')
        self.assertEqual(len(tx.ledger), 2)

    def test_outer_request_controls_rollback_and_shared_decimal_limit(self):
        tx = FakeRequest()
        service = r.RequestService(lambda: tx)
        tx.fail_stage = True
        with self.assertRaisesRegex(RuntimeError, 'synthetic stage failure'):
            tx.run(lambda: service.stage_usage(old.Command('k1', 'a')))
        self.assertFalse(tx.pending)
        self.assertFalse(tx.keys)
        tx.fail_stage = False
        self.assertEqual(tx.run(lambda: service.stage_usage(old.Command('k1', 'a'))).status, 'staged')
        with self.assertRaises(r.Denied):
            tx.run(lambda: service.stage_usage(old.Command('k2', 'b')))
        self.assertNotIn('k2', tx.keys)
        tx.sources['b'] = replace(tx.sources['b'], quantity=D('40.000'))
        self.assertEqual(tx.run(lambda: service.stage_usage(old.Command('k2', 'b'))).status, 'staged')
        self.assertEqual(len(tx.ledger), 3)

    def test_missing_uow_obligations_fail_closed(self):
        from knitwear_shipping.domain import request_transaction as r
        tx = FakeRequest()
        tx.capabilities = frozenset()
        with self.assertRaises(r.Denied):
            r.RequestService(lambda: tx).stage_usage(old.Command('k', 'a'))
        self.assertFalse(tx.pending)

    def test_invalid_stage_result_must_raise_so_outer_request_can_roll_back(self):
        from knitwear_shipping.domain import request_transaction as r
        tx = FakeRequest()
        original = tx.stage
        def broken(command, snap):
            original(command, snap)
            return ''
        tx.stage = broken
        try:
            with self.assertRaises(r.Denied):
                r.RequestService(lambda: tx).stage_usage(old.Command('k', 'a'))
        finally:
            tx.rollback()
        self.assertEqual(tx.pending, [])
        self.assertEqual(tx.keys, {})

    def test_idempotency_and_reauthorization(self):
        from knitwear_shipping.domain import request_transaction as r
        tx = FakeRequest()
        service = r.RequestService(lambda: tx)
        first = service.stage_usage(old.Command('k', 'a'))
        self.assertEqual(service.stage_usage(old.Command('k', 'a')), first)
        self.assertEqual(len(tx.pending), 1)
        tx.commit()
        self.assertEqual(service.stage_usage(old.Command('k', 'a')), first)
        with self.assertRaises(r.Conflict): service.stage_usage(old.Command('k', 'b'))
        with self.assertRaises(r.Conflict): service.stage_usage(old.Command('other', 'a'))
        tx.authorized = False
        with self.assertRaises(r.Denied): service.stage_usage(old.Command('k', 'a'))
        self.assertEqual(len(tx.ledger), 2)

    def test_denies_untrusted_snapshot_before_staging(self):
        from knitwear_shipping.domain import request_transaction as r
        for condition in ('authorization', 'ownership', 'coverage', 'unknown', 'foreign'):
            with self.subTest(condition=condition):
                tx = FakeRequest()
                if condition == 'authorization': tx.authorized = False
                if condition == 'ownership': tx.owned = False
                if condition == 'coverage': tx.coverage = False
                if condition == 'unknown': tx.ledger = ()
                if condition == 'foreign': tx.sources['a'] = replace(tx.sources['a'], permit_id='other')
                with self.assertRaises(r.Denied):
                    r.RequestService(lambda: tx).stage_usage(old.Command('k', 'a'))
                self.assertEqual(tx.pending, [])
