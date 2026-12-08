import importlib
import pathlib
import sys
import types
import unittest
from unittest.mock import patch


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
APPS = ("accessories_management", "yarn_management")


class PermissionDenied(Exception):
    pass


class InventoryReadPermissionsTests(unittest.TestCase):
    def setUp(self):
        self.readable = set()
        self.rows = {}
        frappe = types.ModuleType("frappe")
        frappe._ = lambda message: message
        frappe.whitelist = lambda: lambda function: function
        frappe.has_permission = self.has_permission
        frappe.get_list = self.get_list
        frappe.get_roles = lambda: []
        frappe.db = types.SimpleNamespace(exists=lambda doctype, name: True)
        self.enterContext(patch.dict(sys.modules, {"frappe": frappe}))
        app_paths = [str(REPO_ROOT / "apps" / app) for app in APPS]
        self.enterContext(patch.object(sys, "path", app_paths + sys.path))
        self.accessories = importlib.import_module("accessories_management.api")
        self.yarn = importlib.import_module("yarn_management.api")

    def has_permission(self, doctype, permission_type, *, throw=False):
        allowed = permission_type == "read" and doctype in self.readable
        if throw and not allowed:
            raise PermissionDenied(doctype)
        return allowed

    def get_list(self, doctype, *, fields=None, pluck=None, parent_doctype=None, **kwargs):
        self.has_permission(parent_doctype or doctype, "read", throw=True)
        rows = self.rows.get(doctype, [])
        if doctype == "Completion Order Stage":
            filters = kwargs["filters"]
            rows = [
                row for row in rows
                if row["parent"] in filters["parent"][1]
                and row["parenttype"] == filters["parenttype"]
                and row["parentfield"] == filters["parentfield"]
            ]
        if fields == [{"COUNT": "name", "as": "count"}]:
            return [{"count": len(rows)}]
        if pluck:
            return [row[pluck] for row in rows]
        return [dict(row) for row in rows]

    def test_dashboards_require_read_access_to_primary_doctype(self):
        for dashboard in (self.accessories.get_dashboard_data, self.yarn.get_yarn_dashboard_data):
            with self.subTest(dashboard=dashboard.__name__):
                with self.assertRaises(PermissionDenied):
                    dashboard()

    def test_yarn_dashboard_keeps_readable_records_when_other_sources_are_denied(self):
        self.readable.update(("Yarn Record", "Yarn Shelf Location", "Yarn Issue"))
        self.rows["Yarn Record"] = [
            {"name": "Yarn 1", "customer": "Customer 1", "is_stocked": 1, "shelf_location": "A"}
        ]
        self.rows["Yarn Shelf Location"] = [{"location_code": "A"}]
        self.rows["Yarn Issue"] = [{"name": "Issue 1"}, {"name": "Issue 2"}]

        result = self.yarn.get_yarn_dashboard_data()
        self.assertEqual([row["name"] for row in result["records"]], ["Yarn 1"])
        self.assertEqual(result["shelf_locations"][0]["items"], result["records"])
        self.assertEqual(result["filters"]["customers"], ["Customer 1"])
        self.assertEqual(result["kpis"]["pending_issue_count"], 2)
        self.assertEqual(result["kpis"]["pending_return_count"], 0)
        self.assertEqual(result["uncompleted_style_yarns"], [])

    def test_defective_view_keeps_readable_batch_without_inspection_details(self):
        self.readable.add("Accessory Record")
        self.rows["Accessory Record"] = [
            {"name": "Batch 1", "customer": "Customer 1", "received_qty": 8, "latest_inspection": "QC 1"}
        ]

        result = self.accessories.get_defective_accessories()
        self.assertEqual([row["name"] for row in result["batch_failed_items"]], ["Batch 1"])
        self.assertEqual(result["batch_failed_items"][0]["qa_remarks"], "")
        self.assertEqual(result["sporadic_items"], [])
        self.assertEqual(result["summary"]["batch_failed_qty"], 8)
        self.assertEqual(result["filters"]["customers"], ["Customer 1"])

    def test_accessories_dashboard_excludes_finished_label_stage(self):
        self.readable.update(("Accessory Record", "Production Order", "Completion Order"))
        self.rows["Production Order"] = [{"name": "PO 1"}, {"name": "PO 2"}]
        self.rows["Completion Order"] = [
            {"name": "CO 1", "production_order": "PO 1"},
            {"name": "CO 2", "production_order": "PO 2"},
        ]
        self.rows["Completion Order Stage"] = [
            {"parent": "CO 1", "parenttype": "Completion Order", "parentfield": "stages"}
        ]

        dashboard = self.accessories.get_dashboard_data()
        self.assertEqual([order["name"] for order in dashboard["uncompleted_label_orders"]], ["PO 2"])
        self.assertEqual(dashboard["kpis"]["uncompleted_label_styles_count"], 1)

    def test_pickers_and_home_badges_only_use_readable_sources(self):
        for api, prefix in ((self.accessories, "Accessory"), (self.yarn, "Yarn")):
            with self.subTest(prefix=prefix):
                record_type = f"{prefix} Record"
                shelf_type = f"{prefix} Shelf Location"
                self.readable.update((shelf_type, f"{prefix} Issue"))
                self.rows[shelf_type] = [{"location_code": "A"}]
                self.rows[f"{prefix} Issue"] = [{"name": "Issue 1"}]

                self.assertEqual(api.get_home_summary()["pending_issue_count"], 1)
                self.assertEqual(api.get_home_summary()["in_stock_count"], 0)
                self.assertEqual(api.get_shelf_map_for_picker()[0]["item_count"], 0)

                self.readable.add(record_type)
                self.rows[record_type] = [{"shelf_location": "A", "style_no": "Style 1"}]
                self.assertEqual(api.get_shelf_map_for_picker()[0]["item_count"], 1)
