"""Synthetic unit tests only; these do not establish a site's ACL safety."""
import importlib
from contextlib import contextmanager
import json
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import create_autospec

import unittest

APP = Path(__file__).resolve().parents[1] / "apps/knitwear_shipping"
sys.path.insert(0, str(APP))
COMPANY = "EXAMPLE KNITWEAR CO., LTD."


class Meta:
    def __init__(self, path):
        data = json.loads(path.read_text())
        self.fields = {f['fieldname']: SimpleNamespace(**({'permlevel': 0, 'options': None} | f)) for f in data['fields']}
    def get_field(self, fieldname):
        return self.fields.get(fieldname)
    def get_masked_fields(self, parenttype=None):
        return []


class Record(SimpleNamespace):
    def get(self, name):
        return getattr(self, name, None)


@contextmanager
def make_env():
    base = APP / 'knitwear_shipping/knitwear_shipping/doctype'
    names = ['cdc_permit', 'cdc_permit_line', 'shipping_import_document', 'shipping_import_line']
    metas = {json.loads((base/n/(n+'.json')).read_text())['name']: Meta(base/n/(n+'.json')) for n in names}
    row = Record(doctype='CDC Permit Line', parent='SYNTHETIC-1', parenttype='CDC Permit', parentfield='lines', category='Yarn', quantity=12, uom='Kg')
    doc = Record(doctype='CDC Permit', name='SYNTHETIC-1', company=COMPANY, permit_number='TEST', lines=[row])
    f = ModuleType('frappe')
    f.session = SimpleNamespace(user='synthetic@example.invalid')
    # Frappe's public v16.55.2 wrapper signature, including keyword-only args.
    def has_permission(doctype=None, ptype='read', doc=None, user=None, throw=False, *,
                       parent_doctype=None, debug=False, ignore_share_permissions=False):
        pass
    # Frappe get_doc is a dispatcher with variadic arguments.
    def get_doc(*args, **kwargs):
        pass
    def get_meta(doctype, cached=True):
        pass
    f.has_permission = create_autospec(has_permission, return_value=True)
    f.get_doc = create_autospec(get_doc, return_value=doc)
    f.get_meta = create_autospec(get_meta, side_effect=lambda doctype, cached=True: metas[doctype])
    module_name = 'knitwear_shipping.services.cdc_documents'
    package = importlib.import_module('knitwear_shipping.services')
    missing = object()
    old_frappe = sys.modules.get('frappe', missing)
    old_module = sys.modules.pop(module_name, missing)
    old_attribute = getattr(package, 'cdc_documents', missing)
    sys.modules['frappe'] = f
    try:
        module = importlib.import_module(module_name)
        yield module, f, doc, row, metas
    finally:
        for key, previous in (('frappe', old_frappe), (module_name, old_module)):
            if previous is missing:
                sys.modules.pop(key, None)
            else:
                sys.modules[key] = previous
        if old_attribute is missing:
            if hasattr(package, 'cdc_documents'):
                delattr(package, 'cdc_documents')
        else:
            package.cdc_documents = old_attribute


class TestCDCDocuments(unittest.TestCase):
    def test_private_identity_projection_uses_loaded_parent_and_basis(self):
        with make_env() as env:
            module, f, doc, row, metas = env
            row.name = 'SYNTHETIC-LINE-1'
            row.basis = 'VAL'
            result = module._read_cdc_source_identity('CDC Permit', 'SYNTHETIC-1')
            assert result == {
                'doctype': 'CDC Permit', 'name': 'SYNTHETIC-1', 'company': COMPANY,
                'lines': [{'doctype': 'CDC Permit Line', 'name': 'SYNTHETIC-LINE-1',
                           'parent': 'SYNTHETIC-1', 'parenttype': 'CDC Permit',
                           'parentfield': 'lines', 'basis': 'VAL'}],
            }
            public = module.read_cdc_document('CDC Permit', 'SYNTHETIC-1')
            assert 'name' not in public['lines'][0]
            assert 'basis' not in public['lines'][0]

    def test_private_import_identity_does_not_return_numeric_values(self):
        with make_env() as (module, f, doc, row, metas):
            doc.doctype = 'Shipping Import Document'
            row.doctype = 'Shipping Import Line'
            row.parenttype = doc.doctype
            row.name = 'SYNTHETIC-LINE-1'
            row.quantity = 0.1
            doc.declaration_amount = 0.1
            result = module._read_cdc_source_identity(doc.doctype, doc.name)
            assert result == {'doctype': doc.doctype, 'name': doc.name, 'company': COMPANY,
                              'lines': [{'doctype': row.doctype, 'name': row.name,
                                         'parent': doc.name, 'parenttype': doc.doctype,
                                         'parentfield': 'lines'}]}

    def test_private_projection_denies_forged_rows_and_invalid_identities(self):
        for attr, value in [('parent', 'OTHER'), ('parenttype', 'OTHER'),
                            ('parentfield', 'OTHER'), ('doctype', 'OTHER'),
                            ('name', ''), ('name', None), ('name', 7)]:
            with self.subTest(attr=attr, value=value), make_env() as (module, f, doc, row, metas):
                row.name = 'SYNTHETIC-LINE-1'
                row.basis = 'Quantity'
                setattr(row, attr, value)
                with self.assertRaisesRegex(PermissionError, '^Document not permitted$'):
                    module._read_cdc_source_identity(doc.doctype, doc.name)

    def test_private_projection_rejects_duplicate_row_identity(self):
        with make_env() as (module, f, doc, row, metas):
            row.name = 'SYNTHETIC-LINE-1'
            row.basis = 'Quantity'
            doc.lines.append(Record(**vars(row)))
            with self.assertRaisesRegex(PermissionError, '^Document not permitted$'):
                module._read_cdc_source_identity(doc.doctype, doc.name)

    def test_private_projection_enforces_all_permission_and_company_checks(self):
        for deny in [0, 1, 2, 'company', 'name', 'doctype']:
            with self.subTest(deny=deny), make_env() as (module, f, doc, row, metas):
                row.name = 'SYNTHETIC-LINE-1'
                row.basis = 'Quantity'
                if isinstance(deny, int):
                    f.has_permission.side_effect = [True] * deny + [False]
                else:
                    setattr(doc, deny, 'OTHER')
                with self.assertRaisesRegex(PermissionError, '^Document not permitted$'):
                    module._read_cdc_source_identity('CDC Permit', 'SYNTHETIC-1')

    def test_private_projection_denies_inaccessible_table_or_basis(self):
        for case in ['table_perm', 'table_mask', 'table_type', 'basis_perm', 'basis_mask', 'basis_type']:
            with self.subTest(case=case), make_env() as (module, f, doc, row, metas):
                row.name = 'SYNTHETIC-LINE-1'
                row.basis = 'VAL'
                meta = metas['CDC Permit'] if case.startswith('table') else metas['CDC Permit Line']
                field = 'lines' if case.startswith('table') else 'basis'
                if case.endswith('perm'):
                    meta.fields[field].permlevel = 1
                elif case.endswith('type'):
                    meta.fields[field].fieldtype = 'Data'
                else:
                    meta.get_masked_fields = lambda parenttype=None: [SimpleNamespace(fieldname=field)]
                with self.assertRaisesRegex(PermissionError, '^Document not permitted$'):
                    module._read_cdc_source_identity(doc.doctype, doc.name)

    def test_authorized_permit_includes_safe_fields_and_loaded_lines(self):
        with make_env() as env:
            module, f, doc, row, metas = env
            result = module.read_cdc_document('CDC Permit', 'SYNTHETIC-1')
            assert result['permit_number'] == 'TEST'
            assert result['lines'][0]['quantity'] == 12
            assert result['lines'][0]['category'] == 'Yarn'
            assert 'evidence' not in result['lines'][0]
            assert f.get_doc.call_args.args == ('CDC Permit', 'SYNTHETIC-1')

    def test_untrusted_permission_result_fails_closed(self):
        with make_env() as env:
            module, f, *_ = env
            f.has_permission.return_value = "yes"
            with self.assertRaisesRegex(PermissionError, "^Document not permitted$"):
                module.read_cdc_document('CDC Permit', 'SYNTHETIC-1')

    def test_unauthenticated_sessions_are_denied(self):
        for user in ['Guest', '', '  ', None, 7, ['user']]:
            with self.subTest(user=user), make_env() as env:
                module, f, *_ = env
                f.session.user = user
                with self.assertRaisesRegex(PermissionError, '^Document not permitted$'):
                    module.read_cdc_document('CDC Permit', 'SYNTHETIC-1')
                f.get_doc.assert_not_called()

    def test_bad_arguments_have_uniform_denial(self):
        for doctype, name in [('OPA Permit', 'X'), ('CDC Permit', ''), ('CDC Permit', None), ([], 'X')]:
            with self.subTest(doctype=doctype, name=name), make_env() as env:
                module, f, *_ = env
                with self.assertRaisesRegex(PermissionError, '^Document not permitted$'):
                    module.read_cdc_document(doctype, name)
                f.get_doc.assert_not_called()

    def test_all_three_permission_checks_use_real_signature(self):
        for denied_index in [0, 1, 2, None]:
            with self.subTest(denied_index=denied_index), make_env() as env:
                module, f, doc, *_ = env
                calls = []
                # Exact public wrapper signature from Frappe v16.55.2, not its internal API.
                def permission(doctype=None, ptype='read', doc=None, user=None, throw=False, *, parent_doctype=None, debug=False, ignore_share_permissions=False):
                    calls.append((doctype, ptype, doc, user, throw, ignore_share_permissions))
                    return len(calls) - 1 != denied_index
                f.has_permission.side_effect = permission
                if denied_index is None:
                    assert module.read_cdc_document('CDC Permit', 'SYNTHETIC-1')['permit_number'] == 'TEST'
                else:
                    with self.assertRaisesRegex(PermissionError, '^Document not permitted$'):
                        module.read_cdc_document('CDC Permit', 'SYNTHETIC-1')
                expected = [('CDC Permit', 'read', 'SYNTHETIC-1', f.session.user, False, False),
                            ('Company', 'read', COMPANY, f.session.user, False, False),
                            ('CDC Permit', 'read', doc, f.session.user, False, False)]
                assert calls == (expected if denied_index is None else expected[:denied_index+1])

    def test_loaded_identity_and_company_must_match(self):
        for attr, value in [('company', 'other'), ('name', 'other'), ('doctype', 'other'), ('company', None)]:
            with self.subTest(attr=attr, value=value), make_env() as env:
                module, f, doc, *_ = env
                setattr(doc, attr, value)
                with self.assertRaisesRegex(PermissionError, '^Document not permitted$'):
                    module.read_cdc_document('CDC Permit', 'SYNTHETIC-1')

    def test_child_parentage_must_be_consistent(self):
        for attr, value in [('parent', 'other'), ('parenttype', 'other'), ('parentfield', 'other'), ('doctype', 'other'), ('parent', 4)]:
            with self.subTest(attr=attr, value=value), make_env() as env:
                module, f, doc, row, metas = env
                setattr(row, attr, value)
                with self.assertRaisesRegex(PermissionError, '^Document not permitted$'):
                    module.read_cdc_document('CDC Permit', 'SYNTHETIC-1')

    def test_runtime_field_permlevels_and_masks_are_respected(self):
        with make_env() as env:
            module, f, doc, row, metas = env
            metas['CDC Permit'].fields['permit_number'].permlevel = 1
            metas['CDC Permit Line'].fields['quantity'].permlevel = 1
            metas['CDC Permit Line'].get_masked_fields = lambda parenttype=None: [SimpleNamespace(fieldname='category')]
            output = module.read_cdc_document('CDC Permit', 'SYNTHETIC-1')
            assert 'permit_number' not in output
            assert 'quantity' not in output['lines'][0]
            assert 'category' not in output['lines'][0]

    def test_unsafe_table_metadata_omits_children(self):
        with make_env() as env:
            module, f, doc, row, metas = env
            metas['CDC Permit'].fields['lines'].permlevel = 1
            assert 'lines' not in module.read_cdc_document('CDC Permit', 'SYNTHETIC-1')
            assert not any(c.args == ('CDC Permit Line',) for c in f.get_meta.call_args_list)

    def test_import_document_and_line_projection(self):
        with make_env() as env:
            module, f, doc, row, metas = env
            doc.doctype = 'Shipping Import Document'
            row.doctype = 'Shipping Import Line'
            row.parenttype = doc.doctype
            doc.declaration_amount = 123.5
            row.amount = 10.5
            row.description = 'private note'
            row.evidence = 'private attachment'
            output = module.read_cdc_document(doc.doctype, doc.name)
            assert output['declaration_amount'] == 123.5
            assert output['lines'][0]['amount'] == 10.5
            assert 'description' not in output['lines'][0]
            assert 'evidence' not in output['lines'][0]

    def test_bad_value_and_backend_exceptions_are_not_disclosed(self):
        with make_env() as env:
            module, f, doc, row, metas = env
            row.quantity = {'sensitive': 'secret'}
            with self.assertRaisesRegex(PermissionError, '^Document not permitted$') as err:
                module.read_cdc_document('CDC Permit', 'SYNTHETIC-1')
            assert err.exception.__cause__ is None
            assert err.exception.__context__ is None
            f.get_doc.side_effect = RuntimeError('synthetic-secret-123')
            with self.assertRaisesRegex(PermissionError, '^Document not permitted$') as err:
                module.read_cdc_document('CDC Permit', 'SYNTHETIC-1')
            assert err.exception.__cause__ is None
            assert err.exception.__context__ is None

    def test_changed_link_target_is_not_disclosed(self):
        with make_env() as env:
            module, f, doc, row, metas = env
            doc.brand = 'synthetic-user'
            metas['CDC Permit'].fields['brand'].options = 'User'
            output = module.read_cdc_document('CDC Permit', 'SYNTHETIC-1')
            assert 'brand' not in output

    def test_backend_failure_does_not_leak_request_messages(self):
        for failure in ['false', 'permission_exception', 'get_doc_exception']:
            with self.subTest(failure=failure), make_env() as env:
                module, f, *_ = env
                existing = [object(), {'message': 'already present'}]
                f.local = SimpleNamespace(message_log=existing.copy())
                log = f.local.message_log

                def permission(*args, **kwargs):
                    if failure != 'get_doc_exception':
                        log.append('synthetic sensitive permission message')
                        if failure == 'permission_exception':
                            raise RuntimeError('synthetic backend secret')
                        return False
                    return True

                def get_doc(*args, **kwargs):
                    log.append('synthetic sensitive document message')
                    raise RuntimeError('synthetic backend secret')

                f.has_permission.side_effect = permission
                f.get_doc.side_effect = get_doc
                with self.assertRaisesRegex(PermissionError, '^Document not permitted$') as err:
                    module.read_cdc_document('CDC Permit', 'SYNTHETIC-1')
                assert err.exception.__context__ is None
                assert f.local.message_log is log
                assert log == existing

    def test_unusual_log_fails_closed_before_backend_access(self):
        with make_env() as env:
            module, f, *_ = env
            class UntrustedLog(list):
                def __getitem__(self, index):
                    raise RuntimeError('secret')
            log = UntrustedLog(['already present'])
            f.local = SimpleNamespace(message_log=log)
            with self.assertRaisesRegex(PermissionError, '^Document not permitted$') as err:
                module.read_cdc_document('CDC Permit', 'SYNTHETIC-1')
            assert err.exception.__context__ is None
            assert f.local.message_log is log
            f.has_permission.assert_not_called()

    def test_message_log_created_during_failure_is_removed(self):
        with make_env() as env:
            module, f, *_ = env
            f.local = SimpleNamespace()
            def deny(*args, **kwargs):
                f.local.message_log = ['sensitive backend message']
                return False
            f.has_permission.side_effect = deny
            with self.assertRaisesRegex(PermissionError, '^Document not permitted$'):
                module.read_cdc_document('CDC Permit', 'SYNTHETIC-1')
            assert not hasattr(f.local, 'message_log')

    def test_success_does_not_leave_internal_permission_messages(self):
        with make_env() as env:
            module, f, *_ = env
            log = ['preexisting user message']
            f.local = SimpleNamespace(message_log=log)
            def permission(*args, **kwargs):
                log.append('internal permission message')
                return True
            f.has_permission.side_effect = permission
            assert module.read_cdc_document('CDC Permit', 'SYNTHETIC-1')['permit_number'] == 'TEST'
            assert f.local.message_log is log
            assert log == ['preexisting user message']

    def test_replaced_unusual_message_log_is_not_left_exposed(self):
        with make_env() as env:
            module, f, *_ = env
            original = ['preexisting']
            f.local = SimpleNamespace(message_log=original)
            def deny(*args, **kwargs):
                f.local.message_log = ('synthetic secret',)
                return False
            f.has_permission.side_effect = deny
            with self.assertRaisesRegex(PermissionError, '^Document not permitted$') as err:
                module.read_cdc_document('CDC Permit', 'SYNTHETIC-1')
            assert err.exception.__context__ is None
            assert f.local.message_log is original
            assert original == ['preexisting']

    def test_inaccessible_local_proxy_fails_closed(self):
        with make_env() as env:
            module, f, *_ = env
            class UnboundLocal:
                def __getattr__(self, name):
                    raise RuntimeError('local unavailable')
            f.local = UnboundLocal()
            with self.assertRaisesRegex(PermissionError, '^Document not permitted$') as err:
                module.read_cdc_document('CDC Permit', 'SYNTHETIC-1')
            assert err.exception.__context__ is None
            f.has_permission.assert_not_called()
