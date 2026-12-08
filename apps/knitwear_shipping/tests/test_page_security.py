"""Offline metadata checks; effective permissions require a Frappe integration test."""
import importlib.util
import json
import re
import sys
import types
from pathlib import Path
import unittest
from unittest.mock import Mock, patch


PACKAGE = Path(__file__).resolve().parents[1] / 'knitwear_shipping'
PAGE_ROOT = PACKAGE / 'knitwear_shipping' / 'page'
SHIPPING_ROLES = {'Shipping User', 'Shipping Manager'}
DISPATCH_ROLES = SHIPPING_ROLES | {'Export Warehouse', 'Export Finance', 'System Manager'}
PAGES = ('shipping_overview', 'shipping_documents', 'shipping_permits')


class PageSecurityTests(unittest.TestCase):
    def test_role_fixtures_have_importable_names(self):
        roles = json.loads((PACKAGE / 'fixtures' / 'role.json').read_text())
        self.assertEqual({role['role_name'] for role in roles}, DISPATCH_ROLES - {'System Manager'})
        self.assertEqual(len(roles), len(DISPATCH_ROLES) - 1)
        for role in roles:
            with self.subTest(role=role['role_name']):
                self.assertEqual(role['doctype'], 'Role')
                self.assertEqual(role.get('name'), role['role_name'])

    def test_pages_restrict_access_to_shipping_roles(self):
        for slug in PAGES:
            with self.subTest(page=slug):
                page = json.loads((PAGE_ROOT / slug / (slug + '.json')).read_text())
                roles = page['roles']
                self.assertEqual(len(roles), len(SHIPPING_ROLES))
                self.assertTrue(all(set(row) == {'role'} for row in roles))
                self.assertEqual({row['role'] for row in roles}, SHIPPING_ROLES)


    def test_dispatch_board_and_workspace_share_the_dispatch_roles(self):
        page = json.loads((PAGE_ROOT / 'export_dispatch/export_dispatch.json').read_text(encoding='utf-8'))
        self.assertLessEqual(len(page['page_name']), 20)
        self.assertEqual({row['role'] for row in page['roles']}, DISPATCH_ROLES)
        workspace = json.loads(
            (PACKAGE / 'knitwear_shipping/workspace/export_logistics/export_logistics.json').read_text(encoding='utf-8')
        )
        self.assertEqual({row['role'] for row in workspace['roles']}, DISPATCH_ROLES)
        self.assertIn(page['page_name'], {row['link_to'] for row in workspace['shortcuts']})
        workspace_route = re.sub(r'[^a-z0-9]+', '-', workspace['name'].lower()).strip('-')
        self.assertNotEqual(workspace_route, page['page_name'])

    def test_permit_lines_checks_cdc_and_opa_independently(self):
        frappe = types.ModuleType('frappe')
        frappe.PermissionError = PermissionError
        frappe.whitelist = lambda *a, **kw: (lambda fn: fn)
        frappe.throw = lambda msg, exc=ValueError: (_ for _ in ()).throw(exc(msg))
        frappe.db = types.SimpleNamespace(sql=Mock(return_value=[{'document_id': 'DOC-1'}]))
        frappe.has_permission = Mock()
        spec = importlib.util.spec_from_file_location('permit_lines_under_test', PACKAGE / 'permit_lines.py')
        mod = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {'frappe': frappe}):
            spec.loader.exec_module(mod)

        with patch.object(mod, 'frappe', frappe):
            frappe.has_permission.side_effect = lambda dt, _p: dt == 'OPA Permit'
            res = mod.shipping_permit_lines()
            self.assertEqual(res['cdc'], [])
            self.assertEqual(res['opa_import'], [{'document_id': 'DOC-1'}])
            self.assertEqual(res['opa_export'], [{'document_id': 'DOC-1'}])

            frappe.has_permission.side_effect = lambda dt, _p: dt == 'CDC Permit'
            res = mod.shipping_permit_lines()
            self.assertEqual(res['cdc'], [{'document_id': 'DOC-1'}])
            self.assertEqual(res['opa_import'], [])
            self.assertEqual(res['opa_export'], [])

            frappe.has_permission.side_effect = lambda _dt, _p: False
            with self.assertRaises(PermissionError):
                mod.shipping_permit_lines()


if __name__ == '__main__':
    unittest.main()
