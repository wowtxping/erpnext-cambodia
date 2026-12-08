import importlib.util
import sys
import unittest
from datetime import date
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch


PATH = Path(__file__).resolve().parents[1] / "knitwear_shipping/dispatch_dashboard.py"


def load_dashboard():
    frappe = ModuleType("frappe")
    frappe.utils = ModuleType("frappe.utils")
    frappe.utils.nowdate = lambda: "2026-11-27"
    frappe.whitelist = lambda **_kwargs: lambda method: method
    frappe._ = lambda text: text
    frappe.PermissionError = PermissionError
    frappe.get_roles = lambda: ["Shipping User"]
    frappe.has_permission = Mock(return_value=True)

    def throw(message, error=ValueError):
        raise error(message)

    frappe.throw = throw
    spec = importlib.util.spec_from_file_location("dispatch_dashboard_under_test", PATH)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"frappe": frappe, "frappe.utils": frappe.utils}):
        spec.loader.exec_module(module)
    return module, frappe


def dispatch(name, **updates):
    return {
        "name": name,
        "voucher_number": name + "-1",
        "truck_count": 2,
        "carrier_name": "Fixture Carrier",
        "dispatch_date": "2026-11-26",
        "status": "Shipped",
        "shipped_on": "2026-11-20",
        **updates,
    }


def line(parent, po, pieces, customer="Fixture Customer", cartons=1):
    return {
        "parent": parent, "customer": customer, "export_po": po, "style_no": "STYLE",
        "production_order": "PO-" + po, "actual_cartons": cartons, "actual_pieces": pieces,
    }


class DispatchDashboardTests(unittest.TestCase):
    def setUp(self):
        self.module, self.frappe = load_dashboard()
        self.today = date(2026, 11, 27)

    def test_day_week_month_and_year_boundary(self):
        self.assertEqual(self.module.period_bounds("day", self.today), (self.today, self.today))
        self.assertEqual(
            self.module.period_bounds("week", date(2027, 1, 1)),
            (date(2026, 12, 28), date(2027, 1, 3)),
        )
        self.assertEqual(
            self.module.period_bounds("month", date(2028, 2, 3)),
            (date(2028, 2, 1), date(2028, 2, 29)),
        )
        with self.assertRaises(ValueError):
            self.module.period_bounds("year", self.today)

    def test_reminders_trigger_on_exact_days_and_stop_on_receipt_or_payment(self):
        before = self.module.freight_status(dispatch("D", shipped_on="2026-11-21"), self.today)
        invoice = self.module.freight_status(dispatch("D"), self.today)
        before_payment = self.module.freight_status(dispatch("D", shipped_on="2026-11-14"), self.today)
        payment = self.module.freight_status(dispatch("D", shipped_on="2026-11-13"), self.today)
        settled = self.module.freight_status(
            dispatch(
                "D", shipped_on="2026-11-13",
                invoice_received_on="2026-11-22", freight_paid_on="2026-11-26",
            ),
            self.today,
        )
        self.assertFalse(before["invoice_overdue"])
        self.assertTrue(invoice["invoice_overdue"])
        self.assertFalse(before_payment["payment_overdue"])
        self.assertTrue(payment["payment_overdue"])
        self.assertTrue(payment["invoice_overdue"])
        self.assertFalse(any(settled.values()))
        self.assertEqual(self.module.freight_status(dispatch("D", status="Dispatched"), self.today), {})

    def test_period_uses_dispatch_date_for_trucks_and_shipment_date_for_exports(self):
        rows_by_name = {
            "D-TODAY": [line("D-TODAY", "PO-TODAY", 100)],
            "D-PREVIOUS": [
                line("D-PREVIOUS", "PO-TODAY", 200),
                line("D-PREVIOUS", "PO-TODAY", 50, customer="Other Customer"),
                line("D-PREVIOUS", "PO-UNEXPORTED", 0, cartons=0),
            ],
            "D-QUEUE": [],
        }
        scheduled = [dispatch("D-QUEUE", status="Dispatched", shipped_on=None, truck_count=3)]
        shipped = [dispatch("D-TODAY"), dispatch("D-PREVIOUS", invoice_received_on="2026-11-23")]
        frappe = self.frappe
        frappe.get_list = Mock(side_effect=[scheduled, shipped])
        frappe.get_all = Mock(side_effect=lambda _, filters, **__: [
            row for name in filters["parent"][1] for row in rows_by_name[name]
        ])
        data = self.module.get_dashboard("week", "2026-11-20", "export_pos")
        self.assertEqual(data["counts"], {
            "trucks": 3, "export_pos": 2, "actual_cartons": 3, "actual_pieces": 350,
            "missing_invoices": 1, "unpaid_freight": 2, "invoice_overdue": 1, "payment_overdue": 0,
        })
        self.assertEqual([row["actual_pieces"] for row in data["rows"]], [300, 50])
        self.assertEqual(
            [ref["name"] for ref in data["rows"][0]["dispatches"]],
            ["D-TODAY", "D-PREVIOUS"],
        )
        self.assertTrue(frappe.get_list.call_args_list[0].kwargs["filters"]["dispatch_date"])
        self.assertTrue(frappe.get_list.call_args_list[1].kwargs["filters"]["shipped_on"])
        filters = frappe.get_all.call_args.kwargs["filters"]
        self.assertEqual(set(filters["parent"][1]), set(rows_by_name))
        self.assertEqual(filters["parenttype"], self.module.DISPATCH)
        self.assertEqual(filters["parentfield"], "lines")

    def test_warehouse_queue_is_paginated_independently_of_report_period(self):
        queue = [
            dispatch(f"D-{i}", status="Dispatched", shipped_on=None, dispatch_date="2026-11-01")
            for i in range(21)
        ]
        self.frappe.get_list = Mock(side_effect=[[], [], queue])
        self.frappe.get_all = Mock(return_value=[])
        dashboard = self.module.get_dashboard("day", "2026-11-27", "queue", 2)
        self.assertEqual(len(dashboard["rows"]), self.module.PAGE_SIZE)
        self.assertTrue(dashboard["has_next"])
        self.assertEqual(dashboard["page"], 2)
        call = self.frappe.get_list.call_args.kwargs
        self.assertEqual(call["offset"], self.module.PAGE_SIZE)
        self.assertEqual(call["filters"], {"status": "Dispatched"})
        self.assertEqual(dashboard["counts"]["trucks"], 0)

    def test_dashboard_rejects_unrelated_role_and_invalid_input(self):
        self.frappe.get_roles = lambda: ["Employee"]
        with self.assertRaises(PermissionError):
            self.module.get_dashboard()
        self.frappe.get_roles = lambda: ["Export Finance"]
        with self.assertRaises(ValueError):
            self.module.get_dashboard("week", "2026-11-99", "queue")
        with self.assertRaises(ValueError):
            self.module.get_dashboard("day", "2026-11-27", "unavailable")
        with self.assertRaises(ValueError):
            self.module.get_dashboard("month", "2026-11-27", "queue", 0)

    def test_reminder_retries_keep_one_marker_per_user_and_threshold(self):
        frappe, module = self.frappe, self.module
        reminders, notifications = set(), []
        frappe.get_all = Mock(side_effect=lambda table, **_kwargs: {
            "Has Role": ["can@example.invalid", "cannot@example.invalid"],
            "User": ["can@example.invalid", "cannot@example.invalid"],
            module.DISPATCH: ["D-OLD", "D-PAID"],
            module.REMINDER: list(reminders),
        }[table])
        examples = {
            "D-OLD": dispatch("D-OLD", shipped_on="2026-11-13"),
            "D-PAID": dispatch(
                "D-PAID", shipped_on="2026-10-01",
                invoice_received_on="2026-10-10", freight_paid_on="2026-10-15",
            ),
        }
        def read_locked(doctype, name, _fields, *, for_update, **_kwargs):
            self.assertTrue(for_update)
            return examples[name]

        frappe.db = SimpleNamespace(
            get_value=Mock(side_effect=read_locked),
            savepoint=Mock(),
            rollback=Mock(),
        )
        frappe.has_permission.side_effect = lambda _doctype, **kwargs: kwargs["user"].startswith("can@")

        def get_or_new_document(data, name=None):
            if isinstance(data, str):
                return SimpleNamespace(doctype=data, name=name)
            def insert(**kwargs):
                if data["doctype"] == module.REMINDER:
                    reminders.add(kwargs["set_name"])
                else:
                    notifications.append(data)
            return SimpleNamespace(insert=insert)

        frappe.get_doc = Mock(side_effect=get_or_new_document)
        module.send_freight_reminders()
        module.send_freight_reminders()
        self.assertEqual(len(reminders), 2)
        self.assertEqual(len(notifications), 2)
        for log in notifications:
            self.assertEqual(log["document_name"], "D-OLD")
            self.assertEqual(log["for_user"], "can@example.invalid")
            self.assertEqual(log["type"], "Alert")
        self.assertTrue(frappe.db.get_value.call_args.kwargs["for_update"])

    def test_reminder_failure_rolls_back_only_failing_dispatch_batch(self):
        frappe, module = self.frappe, self.module
        reminders, notifications = set(), []
        frappe.get_all = Mock(side_effect=lambda table, **_kwargs: {
            "Has Role": ["can@example.invalid"],
            "User": ["can@example.invalid"],
            module.DISPATCH: ["D-BAD", "D-GOOD"],
            module.REMINDER: list(reminders),
        }[table])
        examples = {
            "D-BAD": dispatch("D-BAD", shipped_on="2026-11-13"),
            "D-GOOD": dispatch("D-GOOD", shipped_on="2026-11-13"),
        }
        frappe.db = SimpleNamespace(
            get_value=Mock(side_effect=lambda _dt, name, _fields, **_kw: examples[name]),
            savepoint=Mock(),
            rollback=Mock(),
        )
        frappe.log_error = Mock()
        frappe.has_permission.return_value = True

        def get_or_new_document(data, name=None):
            if isinstance(data, str):
                return SimpleNamespace(doctype=data, name=name)
            def insert(**kwargs):
                if data["doctype"] == "Notification Log" and data["document_name"] == "D-BAD":
                    raise RuntimeError("bad recipient")
                if data["doctype"] == module.REMINDER:
                    reminders.add(kwargs["set_name"])
                else:
                    notifications.append(data)
            return SimpleNamespace(insert=insert)

        frappe.get_doc = Mock(side_effect=get_or_new_document)
        module.send_freight_reminders()
        frappe.db.rollback.assert_called_once()
        frappe.log_error.assert_called_once()
        self.assertTrue(all(n["document_name"] == "D-GOOD" for n in notifications))
        self.assertEqual(len(notifications), 2)


if __name__ == "__main__":
    unittest.main()
