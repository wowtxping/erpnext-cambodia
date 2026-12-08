"""Read models for export dispatch and scheduled freight reminders."""

from collections import defaultdict
from datetime import date, timedelta
from hashlib import sha256

import frappe
from frappe import _
from frappe.utils import nowdate


DISPATCH = "Export Truck Dispatch"
LINE = "Export Truck Dispatch Line"
REMINDER = "Export Freight Reminder"
ROLES = ("Shipping User", "Shipping Manager", "Export Warehouse", "Export Finance", "System Manager")
REMINDER_ROLES = ("Shipping User", "Shipping Manager", "Export Finance")
PAGE_SIZE = 20
FIELDS = [
    "name", "voucher_number", "dispatch_date", "carrier_name", "truck_count",
    "status", "shipped_on", "invoice_received_on", "freight_paid_on",
]
LINE_FIELDS = [
    "parent", "customer", "export_po", "production_order", "style_no",
    "planned_cartons", "planned_pieces", "actual_cartons", "actual_pieces",
]
METRICS = (
    "trucks", "export_pos", "actual_cartons", "actual_pieces", "missing_invoices",
    "unpaid_freight", "invoice_overdue", "payment_overdue",
)
REMINDER_DAYS = {"Invoice": 7, "Payment": 14}


def period_bounds(period, anchor):
    """Return inclusive date bounds. Weeks start on Monday."""
    if period == "day":
        return anchor, anchor
    if period == "week":
        start = anchor - timedelta(days=anchor.weekday())
        return start, start + timedelta(days=6)
    if period == "month":
        start = anchor.replace(day=1)
        next_month = (start + timedelta(days=32)).replace(day=1)
        return start, next_month - timedelta(days=1)
    raise ValueError("Unsupported period")


def freight_status(dispatch, today):
    """Invoice and payment clocks both start on the shipment date."""
    shipped_on = dispatch.get("shipped_on")
    if dispatch.get("status") != "Shipped" or not shipped_on:
        return {}
    shipment_date = date.fromisoformat(str(shipped_on))
    age = (today - shipment_date).days
    missing = not dispatch.get("invoice_received_on")
    unpaid = not dispatch.get("freight_paid_on")
    return {
        "missing_invoice": missing,
        "unpaid_freight": unpaid,
        "invoice_overdue": missing and age >= REMINDER_DAYS["Invoice"],
        "payment_overdue": unpaid and age >= REMINDER_DAYS["Payment"],
    }


def _group_lines(names):
    """Load only child rows of readable parents supplied by the caller."""
    grouped = defaultdict(list)
    for offset in range(0, len(names), 200):
        for line in frappe.get_all(
            LINE,
            filters={
                "parent": ["in", names[offset:offset + 200]],
                "parenttype": DISPATCH,
                "parentfield": "lines",
            },
            fields=LINE_FIELDS, order_by="parent asc, idx asc", limit=0,
        ):
            grouped[line["parent"]].append(line)
    return grouped


def _dispatch_row(dispatch, lines, today):
    return {
        **{key: dispatch.get(key) for key in FIELDS},
        "customers": sorted({line["customer"] for line in lines if line.get("customer")}),
        "orders": sorted({line["export_po"] for line in lines if line.get("export_po")}),
        "styles": sorted({line["style_no"] for line in lines if line.get("style_no")}),
        **{
            key: sum(int(line.get(key) or 0) for line in lines)
            for key in ("planned_cartons", "planned_pieces", "actual_cartons", "actual_pieces")
        },
        **freight_status(dispatch, today),
    }


def _period_view(truck_dispatches, shipments, lines, today, *, include_rows=True):
    if not include_rows:
        po_keys = set()
        actual_cartons = 0
        actual_pieces = 0
        missing_invoices = 0
        unpaid_freight = 0
        invoice_overdue = 0
        payment_overdue = 0
        for dispatch in shipments:
            for line in lines[dispatch["name"]]:
                cartons = int(line.get("actual_cartons") or 0)
                pieces = int(line.get("actual_pieces") or 0)
                actual_cartons += cartons
                actual_pieces += pieces
                po_number = (line.get("export_po") or "").strip()
                if po_number and (cartons or pieces):
                    po_keys.add(((line.get("customer") or "").strip(), po_number))
            status = freight_status(dispatch, today)
            if status.get("missing_invoice"):
                missing_invoices += 1
            if status.get("unpaid_freight"):
                unpaid_freight += 1
            if status.get("invoice_overdue"):
                invoice_overdue += 1
            if status.get("payment_overdue"):
                payment_overdue += 1
        counts = {
            "trucks": sum(int(row.get("truck_count") or 0) for row in truck_dispatches),
            "export_pos": len(po_keys),
            "actual_cartons": actual_cartons,
            "actual_pieces": actual_pieces,
            "missing_invoices": missing_invoices,
            "unpaid_freight": unpaid_freight,
            "invoice_overdue": invoice_overdue,
            "payment_overdue": payment_overdue,
        }
        return counts, {}

    trucks = [_dispatch_row(dispatch, lines[dispatch["name"]], today) for dispatch in truck_dispatches]
    shipped = [_dispatch_row(dispatch, lines[dispatch["name"]], today) for dispatch in shipments]
    purchase_orders = {}
    for dispatch in shipments:
        for line in lines[dispatch["name"]]:
            po_number = (line.get("export_po") or "").strip()
            if not po_number or not (line.get("actual_cartons") or line.get("actual_pieces")):
                continue
            key = ((line.get("customer") or "").strip(), po_number)
            row = purchase_orders.setdefault(key, {
                "customer": key[0], "export_po": key[1], "actual_cartons": 0, "actual_pieces": 0,
                "dispatches": {},
            })
            for field in ("actual_cartons", "actual_pieces"):
                row[field] += int(line.get(field) or 0)
            row["dispatches"][dispatch["name"]] = dispatch["voucher_number"] or dispatch["name"]
    pos = []
    for order in purchase_orders.values():
        order["dispatches"] = [
            {"name": name, "voucher_number": voucher} for name, voucher in order["dispatches"].items()
        ]
        pos.append(order)
    pos.sort(key=lambda order: (order["customer"], order["export_po"]))

    rows = {
        "trucks": trucks, "export_pos": pos, "actual_cartons": shipped, "actual_pieces": shipped,
        "missing_invoices": [row for row in shipped if row["missing_invoice"]],
        "unpaid_freight": [row for row in shipped if row["unpaid_freight"]],
        "invoice_overdue": [row for row in shipped if row["invoice_overdue"]],
        "payment_overdue": [row for row in shipped if row["payment_overdue"]],
    }
    counts = {key: len(value) for key, value in rows.items()}
    counts.update({
        "trucks": sum(int(row.get("truck_count") or 0) for row in trucks),
        "actual_cartons": sum(row["actual_cartons"] for row in shipped),
        "actual_pieces": sum(row["actual_pieces"] for row in shipped),
    })
    return counts, rows


@frappe.whitelist(methods=["GET", "POST"])
def get_dashboard(period="day", anchor=None, metric="queue", page=1):
    if not set(frappe.get_roles()).intersection(ROLES):
        frappe.throw(_("没有出货看板权限。"), frappe.PermissionError)
    frappe.has_permission(DISPATCH, ptype="read", throw=True)
    today = date.fromisoformat(nowdate())
    try:
        selected = date.fromisoformat(anchor) if anchor else today
        start, end = period_bounds(period, selected)
        page = int(page)
        if not 1 <= page <= 1_000_000 or metric not in (*METRICS, "queue"):
            raise ValueError
    except (ValueError, TypeError, OverflowError):
        frappe.throw(_("请选择正确的日期、统计周期及页码。"))

    date_filter = ["between", [start.isoformat(), end.isoformat()]]
    truck_dispatches = frappe.get_list(
        DISPATCH,
        filters={"status": ["in", ["Dispatched", "Shipped"]], "dispatch_date": date_filter},
        fields=FIELDS, order_by="dispatch_date desc, name desc", limit=0,
    )
    shipments = frappe.get_list(
        DISPATCH, filters={"status": "Shipped", "shipped_on": date_filter},
        fields=FIELDS, order_by="shipped_on desc, name desc", limit=0,
    )
    include_rows = metric != "queue"
    line_parents = list({row["name"] for row in (truck_dispatches + shipments if include_rows else shipments)})
    pos_and_qty = _group_lines(line_parents) if line_parents else defaultdict(list)
    counts, rows_by_metric = _period_view(truck_dispatches, shipments, pos_and_qty, today, include_rows=include_rows)
    offset = (page - 1) * PAGE_SIZE
    if metric == "queue":
        queued = frappe.get_list(
            DISPATCH, filters={"status": "Dispatched"}, fields=FIELDS,
            order_by="dispatch_date asc, name asc", offset=offset, limit=PAGE_SIZE + 1,
        )
        queue_lines = _group_lines([row["name"] for row in queued[:PAGE_SIZE]])
        rows = [_dispatch_row(row, queue_lines[row["name"]], today) for row in queued[:PAGE_SIZE]]
        more = len(queued) > PAGE_SIZE
    else:
        all_rows = rows_by_metric[metric]
        rows = all_rows[offset:offset + PAGE_SIZE]
        more = len(all_rows) > offset + PAGE_SIZE
    return {
        "counts": counts, "rows": rows, "has_next": more, "page": page,
        "anchor": selected.isoformat(), "start": start.isoformat(), "end": end.isoformat(),
    }


def _send_reminder(dispatch, user, kind, existing_reminders=None):
    key = sha256(f'{dispatch["name"]}\\0{kind}\\0{user}'.encode()).hexdigest()
    if existing_reminders is not None:
        if key in existing_reminders:
            return
    elif frappe.db.get_value(REMINDER, key, "name", for_update=True):
        return
    frappe.get_doc({
        "doctype": REMINDER, "dispatch": dispatch["name"], "reminder_kind": kind, "recipient": user,
    }).insert(ignore_permissions=True, set_name=key)
    title = _("货代费发票待跟进") if kind == "Invoice" else _("货代费付款超期")
    body = (
        _("出货已满 7 天，尚未登记收到货代费发票。") if kind == "Invoice"
        else _("出货已满 14 天，尚未登记货代费付款。")
    )
    frappe.get_doc({
        "doctype": "Notification Log", "type": "Alert", "for_user": user, "from_user": "Administrator",
        "document_type": DISPATCH, "document_name": dispatch["name"],
        "subject": title, "email_content": body,
    }).insert(ignore_permissions=True)
    if existing_reminders is not None:
        existing_reminders.add(key)


def send_freight_reminders():
    """Send each overdue alert once, in Desk, to active shipping and finance users with read access."""
    role_members = frappe.get_all(
        "Has Role", filters={"role": ["in", REMINDER_ROLES], "parenttype": "User", "parentfield": "roles"},
        pluck="parent", distinct=True, limit=0,
    )
    if not role_members:
        return
    users = frappe.get_all(
        "User", filters={"name": ["in", sorted(set(role_members))], "enabled": 1, "user_type": "System User"},
        pluck="name", limit=0,
    )
    if not users:
        return
    today = date.fromisoformat(nowdate())
    due = (today - timedelta(days=REMINDER_DAYS["Invoice"])).isoformat()
    names = frappe.get_all(
        DISPATCH, filters={"status": "Shipped", "shipped_on": ["<=", due]},
        or_filters={"invoice_received_on": ["is", "not set"], "freight_paid_on": ["is", "not set"]},
        pluck="name", order_by="name asc", limit=0,
    )
    if not names:
        return
    existing_reminders = set(
        frappe.get_all(
            REMINDER,
            filters={"dispatch": ["in", names]},
            pluck="name",
            limit=0,
        )
    )
    for idx, name in enumerate(names):
        sp = f"freight_reminder_{idx}"
        has_savepoint = hasattr(frappe, "db") and callable(getattr(frappe.db, "savepoint", None))
        if has_savepoint:
            frappe.db.savepoint(sp)
        try:
            # The same row lock serializes payment updates and an overlapping scheduler run.
            dispatch = frappe.db.get_value(DISPATCH, name, FIELDS, as_dict=True, for_update=True)
            if not dispatch:
                continue
            state = freight_status(dispatch, today)
            kinds = [kind for kind in REMINDER_DAYS if state.get(f"{kind.lower()}_overdue")]
            if not kinds:
                continue
            dispatch_doc = frappe.get_doc(DISPATCH, name)
            for user in users:
                if frappe.has_permission(DISPATCH, ptype="read", doc=dispatch_doc, user=user, print_logs=False):
                    for kind in kinds:
                        _send_reminder(dispatch, user, kind, existing_reminders=existing_reminders)
        except Exception:
            if has_savepoint and callable(getattr(frappe.db, "rollback", None)):
                frappe.db.rollback(save_point=sp)
            if callable(getattr(frappe, "log_error", None)):
                frappe.log_error(title=f"Freight reminder failed for {name}")
