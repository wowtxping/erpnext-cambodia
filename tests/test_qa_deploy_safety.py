"""Offline safety checks; never calls Docker or touches deployment files."""
import copy
from contextlib import contextmanager, ExitStack
import datetime as dt
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

path = Path(__file__).resolve().parents[1] / 'scripts/deploy_qa_mobile.py'
spec = importlib.util.spec_from_file_location('deploy_qa_mobile', path)
assert spec is not None and spec.loader is not None
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)


class SafetyTests(unittest.TestCase):
    def setUp(self):
        # Any missed Docker/curl mock must fail without starting a subprocess.
        self.command_guard = patch.object(d.subprocess, 'run', side_effect=AssertionError('External commands forbidden in offline tests'))
        self.command_guard.start()
        self.addCleanup(self.command_guard.stop)

    @contextmanager
    def rollback_io(self, current=None, image_ids=None, config_drift=False):
        m = {'candidate_id': 'candidate-id', 'candidate_page_sha256': 'candidate-page',
             'rollback_ref': 'erpnext-hrms:v16.54.0-wqd-rollback',
             'rollback_id': 'original-id', 'original_page_sha256': 'original-page'}
        snapshot = b'CUSTOM_IMAGE=erpnext-hrms\nCUSTOM_TAG=v16.54.0-wqd-original\nOTHER=old-setting\n'
        current = current or b'CUSTOM_IMAGE=erpnext-hrms\nCUSTOM_TAG=v16.54.0-wqd-candidate\nOTHER=newer-setting\n'
        state = {'env': current, 'configs': 0}
        env, backup = Mock(), Mock()
        env.read_bytes.side_effect = lambda: state['env']
        backup.__truediv__ = Mock(return_value=Mock(read_bytes=Mock(return_value=snapshot)))

        def write_env(body):
            state['env'] = body

        def compose_config():
            state['configs'] += 1
            lines = dict(line.split('=', 1) for line in state['env'].decode().splitlines())
            result = {'services': {s: {'image': lines['CUSTOM_IMAGE'] + ':' + lines['CUSTOM_TAG'],
                                      'environment': {'OTHER': lines['OTHER']}, 'volumes': ['safe']}
                                   for s in d.SERVICES + ['configurator']}}
            if config_drift and state['configs'] > 1:
                result['services']['backend']['volumes'] = ['unsafe']
            return result

        with ExitStack() as stack:
            for name, value in [('ENV', env), ('ROOT', backup)]:
                stack.enter_context(patch.object(d, name, value))
            state['atomic_env'] = stack.enter_context(patch.object(d, 'atomic_env', side_effect=write_env))
            state['inspect'] = stack.enter_context(patch.object(d, 'inspect', side_effect=[{'Id': i} for i in (image_ids or ['original-id', 'original-id'])]))
            state['config'] = stack.enter_context(patch.object(d, 'config', side_effect=compose_config))
            for name in ['recreate', 'health', 'write_receipt']:
                state[name] = stack.enter_context(patch.object(d, name))
            yield m, state

    def test_rollback_preserves_current_nonimage_environment(self):
        # Both explicit rollback and automatic rollback from mixed/partial state
        # must use the live environment, not the old predeployment snapshot.
        for explicit in [True, False]:
            with self.subTest(explicit=explicit), self.rollback_io() as (m, state):
                if explicit:
                    with patch.object(d, 'inspect', return_value={'Image': m['candidate_id']}), patch.object(d, 'runtime_page_hash', return_value=m['candidate_page_sha256']):
                        d.validate_rollback_state(m)
                d.rollback(m)
                self.assertEqual(state['env'], b'CUSTOM_IMAGE=erpnext-hrms\nCUSTOM_TAG=v16.54.0-wqd-rollback\nOTHER=newer-setting\n')
                self.assertEqual(state['configs'], 2)
                state['recreate'].assert_called_once_with()
                state['health'].assert_called_once_with(m['rollback_id'], m['original_page_sha256'])

    def test_rollback_rejects_nonimage_compose_drift_before_recreate(self):
        with self.rollback_io(config_drift=True) as (m, state):
            with self.assertRaisesRegex(AssertionError, 'Unexpected compose/configuration change'):
                d.rollback(m)
            state['recreate'].assert_not_called()
            state['health'].assert_not_called()
            state['write_receipt'].assert_not_called()

    def test_rollback_rejects_retargeted_image_before_mutation_or_recreate(self):
        for image_ids, writes in [(['retargeted-id'], 0), (['original-id', 'retargeted-id'], 1)]:
            with self.subTest(image_ids=image_ids), self.rollback_io(image_ids=image_ids) as (m, state):
                original = state['env']
                with self.assertRaises(AssertionError):
                    d.rollback(m)
                self.assertEqual(state['atomic_env'].call_count, writes)
                if not writes:
                    self.assertEqual(state['env'], original)
                state['recreate'].assert_not_called()
                state['health'].assert_not_called()
                state['write_receipt'].assert_not_called()

    def approval(self):
        now = dt.datetime.now(dt.timezone.utc)
        manifest = b'{"change_id":"test"}'
        executor = b'test executor'
        a = {'change_id': d.CHANGE, 'site': d.SITE,
             'decision': '批准，通过全部检查后立即上线',
             'manifest_sha256': d.sha(manifest), 'executor_sha256': d.sha(executor),
             'independent_review_passed': True,
             'recorded_at': (now-dt.timedelta(minutes=1)).isoformat(),
             'expires_at': (now+dt.timedelta(minutes=10)).isoformat()}
        return a, manifest, executor, now

    def test_fingerprint_initializes_from_sites_directory(self):
        with patch.object(d, 'run', return_value='{"site":"erp.example.com"}') as command:
            self.assertEqual(d.live_fingerprint()['site'], d.SITE)
        args = command.call_args.args[0]
        self.assertIn('-w', args)
        self.assertEqual(args[args.index('-w')+1], '/home/frappe/frappe-bench/sites')

    def test_compose_image_aliases_are_checked(self):
        before = {'services':{s:{'image':'old'} for s in d.SERVICES+['configurator']},
                  'x-backend-defaults':{'image':'old','restart':'unless-stopped'},
                  'x-customizable-image':{'image':'old'}}
        after = copy.deepcopy(before)
        for service in after['services'].values(): service['image']='new'
        for name in ['x-backend-defaults','x-customizable-image']: after[name]['image']='new'
        d.image_only_config(before,copy.deepcopy(after),'new')
        after['x-backend-defaults']['restart']='no'
        with self.assertRaises(AssertionError): d.image_only_config(before,after,'new')

    def test_resume_accepts_only_this_attempts_image_only_states(self):
        original=b'CUSTOM_IMAGE=erpnext-hrms\nCUSTOM_TAG=v16.54.0-wqd\nOTHER=unchanged\n'
        m={'env_sha256':d.sha(original),'candidate_ref':'erpnext-hrms:v16.54.0-wqd-mobile-v1.2.4',
           'rollback_ref':'erpnext-hrms:v16.54.0-wqd-before-mobile'}
        for ref in [m['candidate_ref'],m['rollback_ref']]:
            current=d.image_env(original,ref.split(':',1)[1])
            self.assertEqual(d.validate_resume_env(original,current,m),'erpnext-hrms:v16.54.0-wqd')
        with self.assertRaises(AssertionError): d.validate_resume_env(original,current.replace(b'unchanged',b'drifted'),m)
        with self.assertRaises(AssertionError): d.validate_resume_env(original+b'NEW=drift\n',current,m)

    def test_valid_bound_approval(self):
        d.validate_approval(*self.approval())

    def test_approval_fails_closed(self):
        for key, value in [('change_id','other'), ('site','staging.localhost'),
                           ('decision','not approved'), ('manifest_sha256','tampered'),
                           ('executor_sha256','tampered'), ('independent_review_passed',False),
                           ('expires_at','2000-01-01T00:00:00+00:00'),
                           ('expires_at','2099-01-01T00:00:00+00:00')]:
            with self.subTest(key=key):
                a, m, e, now = self.approval()
                a[key] = value
                with self.assertRaises(AssertionError): d.validate_approval(a,m,e,now)

    def test_only_two_env_fields_change(self):
        body = b'CUSTOM_IMAGE=old\nCUSTOM_TAG=old\nDB_PASSWORD=fictional-unit-test\nOTHER=value\n'
        result = d.image_env(body,'v16.54.0-wqd-mobile-v1.2.4')
        self.assertEqual(result,b'CUSTOM_IMAGE=erpnext-hrms\nCUSTOM_TAG=v16.54.0-wqd-mobile-v1.2.4\nDB_PASSWORD=fictional-unit-test\nOTHER=value\n')
        for invalid in ['x\nDB_HOST=external','latest','v16.54.0-wqd-;bad']:
            with self.assertRaises(AssertionError): d.image_env(body, invalid)
        with self.assertRaises(AssertionError): d.image_env(body+b'CUSTOM_TAG=duplicate\n','v16.54.0-wqd-mobile')

    def test_compose_changes_are_image_only(self):
        before = {'services':{s:{'image':'old','volumes':['safe']} for s in d.SERVICES+['configurator']}}
        after = copy.deepcopy(before)
        for service in after['services'].values(): service['image']='new'
        d.image_only_config(before,copy.deepcopy(after),'new')
        after['services']['backend']['volumes']=['wrong-volume']
        with self.assertRaises(AssertionError): d.image_only_config(before,after,'new')

    def test_explicit_rollback_rejects_newer_deployment(self):
        m={'candidate_id':'approved-image','candidate_page_sha256':'approved-page'}
        with patch.object(d,'inspect',return_value={'Image':'newer-image'}), patch.object(d,'runtime_page_hash',return_value='approved-page'):
            with self.assertRaises(AssertionError): d.validate_rollback_state(m)
        with patch.object(d,'inspect',return_value={'Image':'approved-image'}), patch.object(d,'runtime_page_hash',return_value='approved-page'):
            d.validate_rollback_state(m)


if __name__ == '__main__': unittest.main()
