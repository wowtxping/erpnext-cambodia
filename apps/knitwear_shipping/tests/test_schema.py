"""Offline mechanical checks; not a substitute for Frappe integration tests."""
import ast
import importlib.util
import json
from pathlib import Path
import sys
import types
import unittest

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / 'knitwear_shipping'
DOCTYPES = PKG / 'knitwear_shipping' / 'doctype'


class SchemaTests(unittest.TestCase):
    def test_metadata_and_paths(self):
        files = list(DOCTYPES.glob('*/*.json'))
        schemas = {}
        for path in files:
            doc = json.loads(path.read_text())
            slug = doc['name'].lower().replace(' ', '_')
            self.assertEqual(path.parent.name, slug)
            self.assertEqual(path.stem, slug)
            self.assertEqual(doc['module'], 'Knitwear Shipping')
            self.assertTrue((path.parent / '__init__.py').is_file())
            controller = path.with_suffix('.py')
            tree = ast.parse(controller.read_text())
            self.assertIn(''.join(doc['name'].split()), [n.name for n in tree.body if isinstance(n, ast.ClassDef)])
            fields = [field['fieldname'] for field in doc['fields']]
            self.assertEqual(len(fields), len(set(fields)))
            self.assertEqual(fields, doc['field_order'])
            schemas[doc['name']] = doc
        self.assertEqual(set(schemas), {
            'CDC Permit', 'CDC Permit Line', 'OPA Export Garment Line',
            'OPA Import Panel', 'OPA Permit', 'Shipping Allocation', 'Shipping Brand',
            'Export Truck Dispatch', 'Export Truck Dispatch Line',
            'Export Truck Dispatch Revision', 'Export Freight Reminder',
            'Shipping Export Document', 'Shipping Export Line', 'Shipping Import Document',
            'Shipping Import Invoice', 'Shipping Import Line', 'Shipping Permit Baseline',
            'Shipping Permit Usage', 'Shipping Weight Confirmation',
        })
        self.assertEqual(len(files), len(schemas), 'Duplicate DocType names')
        for doc in schemas.values():
            for field in doc['fields']:
                if field['fieldtype'] == 'Table':
                    self.assertEqual(schemas[field['options']]['istable'], 1)
        self.assertEqual(schemas['Shipping Export Document']['is_submittable'], 1)
        self.assertEqual(schemas['Shipping Allocation']['is_submittable'], 1)
        self.assertIn('OPA Import Panel', schemas)
        self.assertIn('OPA Export Garment Line', schemas)
        self.assertEqual({f['fieldname'] for f in schemas['OPA Permit']['fields']} & {'cif_subtotal', 'original_date', 'corrected_date'}, {'cif_subtotal', 'original_date', 'corrected_date'})
        self.assertIn('fob_amount', {f['fieldname'] for f in schemas['OPA Export Garment Line']['fields']})

    def test_manual_category_weight_confirmation_schema(self):
        path = DOCTYPES / 'shipping_weight_confirmation' / 'shipping_weight_confirmation.json'
        self.assertTrue(path.exists(), 'Manual category confirmation DocType missing')
        doc = json.loads(path.read_text())
        fields = {f['fieldname']: f for f in doc['fields']}
        for name, kind in {'company': 'Link', 'brand': 'Link', 'category': 'Select',
                           'weight': 'Float', 'weight_uom': 'Link', 'reviewed_by': 'Link',
                           'reviewed_on': 'Datetime', 'evidence': 'Attach',
                           'reversal_of': 'Link'}.items():
            self.assertEqual(fields[name]['fieldtype'], kind)
        self.assertIn('direction', fields)
        self.assertEqual(fields['direction']['fieldtype'], 'Select')
        self.assertEqual(fields['direction']['options'], '\nImport\nExport')
        self.assertEqual(fields['reversal_of']['options'], 'Shipping Weight Confirmation')
        self.assertEqual(doc['is_submittable'], 1)
        self.assertFalse(any('lot' in key for key in fields))

    def test_permit_usage_and_opening_baseline_schema(self):
        for slug in ('shipping_permit_usage', 'shipping_permit_baseline'):
            path = DOCTYPES / slug / (slug + '.json')
            self.assertTrue(path.exists(), f'{slug} missing')
            doc = json.loads(path.read_text())
            fields = {f['fieldname']: f for f in doc['fields']}
            self.assertEqual(doc['is_submittable'], 1)
            self.assertEqual(fields['permit_type']['options'], '\nCDC Permit\nOPA Permit')
            self.assertEqual((fields['permit']['fieldtype'], fields['permit']['options']), ('Dynamic Link', 'permit_type'))
            self.assertEqual(fields['usage_scope']['options'], '\nCDC Import\nOPA Import\nOPA Export')
            for name in ('company', 'permit_line_reference', 'quantity', 'uom', 'net_weight', 'net_weight_uom', 'amount', 'currency', 'reviewed_by', 'reviewed_on', 'evidence', 'reversal_of'):
                self.assertIn(name, fields)
            self.assertEqual(fields['reversal_of']['options'], doc['name'])
            self.assertEqual(fields['uom']['options'], 'UOM')
            self.assertEqual(fields['net_weight_uom']['options'], 'UOM')
            if slug.endswith('baseline'):
                self.assertNotIn('brand', fields)
                self.assertEqual(fields['baseline_status']['options'], '\nUnknown\nConfirmed')
                self.assertNotIn('default', fields['baseline_status'])
                for name in ('quantity', 'net_weight', 'amount'):
                    self.assertNotIn('default', fields[name])
            else:
                self.assertEqual(fields['brand']['options'], 'Shipping Brand')
                self.assertEqual(fields['import_document']['options'], 'Shipping Import Document')
                self.assertEqual(fields['export_document']['options'], 'Shipping Export Document')

    def test_composition_and_original_permit_text(self):
        def fields(slug):
            doc = json.loads((DOCTYPES / slug / (slug + '.json')).read_text())
            return {f['fieldname']: f for f in doc['fields']}
        export = fields('shipping_export_line')
        self.assertEqual(export['composition_class']['options'], '\n100% Cashmere\nOther including blends\nUnresolved')
        self.assertEqual(export['source_composition']['fieldtype'], 'Small Text')
        opa = fields('opa_permit')
        self.assertEqual(opa['original_date_text']['fieldtype'], 'Data')
        cdc = fields('cdc_permit')
        self.assertEqual(cdc['cdc_original_opinion']['fieldtype'], 'Long Text')
        self.assertEqual(cdc['gdce_original_opinion']['fieldtype'], 'Long Text')
        for doc in (opa, cdc):
            self.assertIn('not a quota', doc['brand']['label'].lower())

    def test_all_selects_start_empty(self):
        for path in DOCTYPES.glob('*/*.json'):
            for field in json.loads(path.read_text())['fields']:
                if field['fieldtype'] == 'Select':
                    with self.subTest(path=path, field=field['fieldname']):
                        self.assertTrue(field['options'].startswith('\n'))
                        self.assertFalse(field.get('default'))

    def test_json_and_python_parse(self):
        json_files = list(DOCTYPES.glob('*/*.json')) + list((PKG / 'fixtures').glob('*.json'))
        self.assertTrue(json_files)
        self.assertEqual({p.name for p in (PKG / 'fixtures').glob('*.json')}, {'role.json'})
        for path in json_files:
            json.loads(path.read_text())
        for path in ROOT.rglob('*.py'):
            if 'domain' not in path.relative_to(ROOT).parts:
                compile(path.read_bytes(), str(path), 'exec')
        roles = json.loads((PKG / 'fixtures' / 'role.json').read_text())
        self.assertEqual({r['role_name'] for r in roles},
                         {'Shipping User', 'Shipping Manager', 'Export Warehouse', 'Export Finance'})

    def test_server_submission_guards(self):
        # Stub only the framework dependency: exercise actual controller methods,
        # not the Frappe save/submit transaction or permission machinery.
        class Blocked(Exception):
            pass
        frappe = types.ModuleType('frappe')
        def throw(message):
            raise Blocked(message)
        setattr(frappe, 'throw', throw)
        model = types.ModuleType('frappe.model')
        document = types.ModuleType('frappe.model.document')
        setattr(document, 'Document', type('Document', (), {}))
        originals = {key: sys.modules.get(key) for key in ('frappe', 'frappe.model', 'frappe.model.document')}
        sys.modules.update({'frappe': frappe, 'frappe.model': model, 'frappe.model.document': document})
        try:
            submittable = [json.loads(path.read_text()) for path in DOCTYPES.glob('*/*.json')]
            submittable = [doc['name'] for doc in submittable if doc.get('is_submittable')]
            self.assertIn('Shipping Import Invoice', submittable)
            for name in submittable:
                slug = name.lower().replace(' ', '_')
                path = DOCTYPES / slug / (slug + '.py')
                spec = importlib.util.spec_from_file_location('test_' + slug, path)
                assert spec is not None and spec.loader is not None
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                obj = getattr(module, ''.join(name.split()))()
                obj.docstatus = 0
                obj.company = None
                obj.validate()
                with self.assertRaises(Blocked):
                    obj.before_submit()
                if name not in ('Shipping Export Document', 'Shipping Allocation'):
                    with self.assertRaises(Blocked):
                        obj.on_submit()
                for company in (None, '', 'EXAMPLE KNITWEAR CO., LTD.'):
                    obj.company = company
                    obj.validate()
                for company in ('EXAMPLE', 'Other Company', ' EXAMPLE KNITWEAR CO., LTD.'):
                    obj.company = company
                    with self.subTest(doctype=name, company=company), self.assertRaises(Blocked):
                        obj.validate()
                obj.company = None
                obj.docstatus = 1
                with self.assertRaises(Blocked):
                    obj.validate()
        finally:
            for key, original in originals.items():
                if original is None:
                    sys.modules.pop(key, None)
                else:
                    sys.modules[key] = original


if __name__ == '__main__':
    unittest.main()
