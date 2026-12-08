"""Setup and Production Order lookup for truck dispatch."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import cint

SHIPPING_ROLES = ("Shipping User", "Shipping Manager")
SOURCE_DOCTYPE = "Production Order"
LOOKUP_FIELDS = ("name", "style_no", "customer", "po_no")


def setup_dispatch() -> None:
    from frappe.permissions import add_permission

    if not frappe.db.exists("DocType", SOURCE_DOCTYPE):
        return

    use_custom_permissions = frappe.db.exists("Custom DocPerm", {"parent": SOURCE_DOCTYPE})
    permission_doctype = "Custom DocPerm" if use_custom_permissions else "DocPerm"
    for role in SHIPPING_ROLES:
        if not frappe.db.exists("Role", role):
            continue
        filters = {"parent": SOURCE_DOCTYPE, "role": role, "permlevel": 0}
        if not frappe.db.exists(permission_doctype, filters):
            add_permission(SOURCE_DOCTYPE, role, permlevel=0, ptype="read")
    frappe.clear_cache(doctype=SOURCE_DOCTYPE)


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def search_production_orders(doctype, txt, searchfield, start, page_len, filters, as_dict=False):
    if doctype != SOURCE_DOCTYPE or not set(frappe.get_roles()).intersection((*SHIPPING_ROLES, "System Manager")):
        frappe.throw(_("仅船务人员可查询派车用生产单"), frappe.PermissionError)

    frappe.has_permission(SOURCE_DOCTYPE, "read", throw=True)
    term = (txt or "").strip()[:80]
    matches = [[field, "like", f"%{term}%"] for field in ("name", "style_no", "po_no")] if term else []
    return frappe.get_list(
        SOURCE_DOCTYPE,
        fields=list(LOOKUP_FIELDS),
        or_filters=matches,
        order_by="modified desc, name asc",
        limit_start=max(0, cint(start)),
        limit_page_length=min(50, max(1, cint(page_len))),
        as_list=not as_dict,
    )
