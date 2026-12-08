import frappe


@frappe.whitelist()
def shipping_permit_lines():
    """Desk rows for the permits page. Used and remaining stay uncomputed here."""
    can_cdc = bool(frappe.has_permission("CDC Permit", "read"))
    can_opa = bool(frappe.has_permission("OPA Permit", "read"))
    if not can_cdc and not can_opa:
        frappe.throw("Not permitted", frappe.PermissionError)
    cdc = (
        frappe.db.sql(
            """
            select c.document_id,
                cast(c.original_issue_date as char) as issue_date,
                cast(c.original_expiry_date as char) as expiry_date,
                l.idx, ifnull(l.category, '') as category,
                ifnull(l.description, '') as description,
                l.quantity, ifnull(l.uom, '') as uom,
                l.amount, ifnull(l.currency, '') as currency,
                ifnull(l.basis, '') as basis
            from `tabCDC Permit Line` l
            inner join `tabCDC Permit` c on c.name = l.parent
            where c.docstatus < 2
            order by c.document_id, l.idx
            """,
            as_dict=True,
        )
        if can_cdc
        else []
    )
    opa_import = (
        frappe.db.sql(
            """
            select p.document_id, ifnull(p.original_date_text, '') as printed_dates,
                l.idx, ifnull(l.category, '') as category,
                ifnull(l.description, '') as description,
                ifnull(l.panel_type, '') as panel_type,
                l.quantity, ifnull(l.uom, '') as uom
            from `tabOPA Import Panel` l
            inner join `tabOPA Permit` p on p.name = l.parent
            where p.docstatus < 2
            order by p.document_id, l.idx
            """,
            as_dict=True,
        )
        if can_opa
        else []
    )
    opa_export = (
        frappe.db.sql(
            """
            select p.document_id, ifnull(p.original_date_text, '') as printed_dates,
                l.idx, ifnull(l.garment_description, '') as description,
                l.quantity, ifnull(l.uom, '') as uom, l.fob_amount
            from `tabOPA Export Garment Line` l
            inner join `tabOPA Permit` p on p.name = l.parent
            where p.docstatus < 2
            order by p.document_id, l.idx
            """,
            as_dict=True,
        )
        if can_opa
        else []
    )
    return {"cdc": cdc, "opa_import": opa_import, "opa_export": opa_export}
