"""Exercise dispatch input validation without creating any task or report.
Run inside the bench sites directory; reads the currently saved API script.
"""
import json
import unittest
import frappe
from frappe.utils.safe_exec import safe_exec

frappe.init(site='erp.example.com', sites_path='.')
frappe.connect()
frappe.set_user('user1@example.com')
source = frappe.db.get_value('Server Script', 'QC task dispatch', 'script')
prefix = source.split('created = []', 1)[0]
members = frappe.db.sql("""select m.user from `tabUser Group Member` m
 join `tabUser` u on u.name=m.user where m.parent='QC' and u.enabled=1 order by m.idx""", pluck=True)
assert len(members) >= 2
before_count = frappe.db.count('QC Inspection Task')

class DispatchInputs(unittest.TestCase):
    def normalized(self, value):
        frappe.local.form_dict = frappe._dict(po='validation-only-not-an-order', stage='中期 In-line', qcs=value)
        context, _ = safe_exec(prefix + '\nvalidation_result = qcs', script_filename='dispatch_validation_probe')
        return context['validation_result']

    def test_single_selection_serialized_by_frappe(self):
        self.assertEqual(self.normalized(json.dumps(members[:1])), members[:1])

    def test_multiple_selections_serialized_by_frappe(self):
        self.assertEqual(self.normalized(json.dumps(members[:2])), members[:2])

    def test_all_current_group_members(self):
        self.assertEqual(self.normalized(json.dumps(members)), members)

    def test_native_list(self):
        self.assertEqual(self.normalized(members[:2]), members[:2])

    def test_legacy_comma_separated(self):
        self.assertEqual(self.normalized(','.join(members[:2])), members[:2])

    def test_outsider_rejected(self):
        with self.assertRaises(frappe.ValidationError):
            self.normalized(json.dumps(['outsider-invalid@example.invalid']))

if __name__ == '__main__':
    try:
        result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(DispatchInputs))
        assert frappe.db.count('QC Inspection Task') == before_count, 'Probe changed task count'
        print('Validation-only: no task/report insertion executed')
        raise SystemExit(0 if result.wasSuccessful() else 1)
    finally:
        frappe.db.rollback()
        frappe.destroy()
