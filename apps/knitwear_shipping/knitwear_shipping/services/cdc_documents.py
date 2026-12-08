"""Internal read-only CDC and import gateway; not a whitelisted endpoint.

Only the explicitly enumerated business fields below are returned. Runtime
DocField metadata must still match the expected type and permlevel zero;
fields currently masked for the session user are omitted. Child rows come
only from the loaded, authorized parent's ``lines`` table. Attachment,
description, and note fields are not selected. String values are not inspected
or sanitized; even selected business fields may contain URLs or people's names.

Frappe v16.55.2's public has_permission wrapper checks named and loaded
documents, using its default share behavior; this gateway does not forbid row
shares. Company equality is checked on the loaded document. Effective site
share policies and ACLs have not been tested. Document.apply_fieldlevel_read_permissions
uses parent permissions for child fields. Meta.get_masked_fields handles
session-specific mask permissions. Synthetic tests are not site ACL verification;
this is not approved for external exposure without site-specific permission and
lifecycle review.
"""
from datetime import date
from decimal import Decimal
import math

import frappe

_COMPANY = 'EXAMPLE KNITWEAR CO., LTD.'
_COMMON = {'company': 'Link', 'brand': 'Link', 'customer': 'Link',
           'document_id': 'Data', 'document_date': 'Date', 'review_status': 'Select'}
_SPECS = {
    'CDC Permit': ({**_COMMON, 'permit_number': 'Data', 'original_issue_date': 'Date',
                    'original_expiry_date': 'Date', 'cdc_endorsement': 'Select',
                    'cdc_endorsement_date': 'Date', 'gdce_endorsement': 'Select',
                    'gdce_endorsement_date': 'Date'}, 'CDC Permit Line'),
    'Shipping Import Document': ({**_COMMON, 'invoice': 'Link', 'declaration_currency': 'Link',
                                  'declaration_amount_known': 'Check',
                                  'declaration_amount': 'Currency'}, 'Shipping Import Line'),
}
_LINK_TARGETS = {'company': 'Company', 'brand': 'Shipping Brand', 'customer': 'Customer',
                 'invoice': 'Shipping Import Invoice', 'declaration_currency': 'Currency',
                 'uom': 'UOM', 'net_weight_uom': 'UOM', 'currency': 'Currency'}
_LINE = {'category': 'Select', 'quantity': 'Float', 'uom': 'Link',
         'net_weight': 'Float', 'net_weight_uom': 'Link', 'amount': 'Currency',
         'currency': 'Link'}

_MISSING = object()


def _message_log_snapshot():
    # An absent local is supported by offline callers; an unbound proxy raises
    # and is denied before any backend call can append an unseen message.
    try:
        local = frappe.local
    except AttributeError:
        return None, _MISSING, None
    log = getattr(local, 'message_log', _MISSING)
    if log is _MISSING:
        return local, log, None
    # Never invoke overridden list methods on an untrusted log object.
    if type(log) is not list:
        raise PermissionError
    return local, log, log[:]


def _restore_message_log(snapshot):
    local, original, entries = snapshot
    if local is None:
        return
    current = getattr(local, 'message_log', _MISSING)
    if original is _MISSING:
        if current is not _MISSING:
            delattr(local, 'message_log')
            if type(current) is not list:
                raise PermissionError
    else:
        # Restore the exact original list and its entries, including identity.
        original[:] = entries
        if current is not original:
            local.message_log = original
            if current is not _MISSING and type(current) is not list:
                raise PermissionError


def _project(record, meta, fields, parenttype=None):
    masked = {df.fieldname for df in meta.get_masked_fields(parenttype=parenttype)}
    result = {}
    for name, fieldtype in fields.items():
        df = meta.get_field(name)
        if (not df or type(df.permlevel) is not int or df.permlevel != 0
                or df.fieldtype != fieldtype or name in masked
                or (fieldtype == 'Link' and df.options != _LINK_TARGETS[name])):
            continue
        value = record.get(name)
        if value is None:
            result[name] = None
        elif fieldtype in ('Data', 'Link', 'Select') and type(value) is str:
            result[name] = value
        elif fieldtype == 'Date' and type(value) in (str, date):
            result[name] = value.isoformat() if type(value) is date else value
        elif fieldtype == 'Check' and type(value) in (int, bool) and value in (0, 1):
            result[name] = int(value)
        elif fieldtype in ('Float', 'Currency') and type(value) in (int, float, Decimal) and math.isfinite(value):
            result[name] = value
        else:
            raise PermissionError
    return result


def read_cdc_document(doctype, name):
    """Read one named permitted document, or raise a uniform PermissionError."""
    try:
        snapshot = _message_log_snapshot()
        try:
            output = _read_cdc_document(doctype, name)
        finally:
            _restore_message_log(snapshot)
        return output
    except Exception:
        pass
    raise PermissionError('Document not permitted') from None


def _read_cdc_source_identity(doctype, name):
    """Private identity-only projection; not an exact-value or authorization snapshot.

    The caller must re-read under its own transaction and validate lifecycle,
    basis and completeness. No numeric fields are returned by this function.
    """
    try:
        snapshot = _message_log_snapshot()
        try:
            output = _read_cdc_document(doctype, name, identity_only=True)
        finally:
            _restore_message_log(snapshot)
        return output
    except Exception:
        pass
    raise PermissionError('Document not permitted') from None


def _read_cdc_document(doctype, name, *, identity_only=False):
    try:
        user = frappe.session.user
        if (type(user) is not str or not user.strip() or user == 'Guest'
                or type(doctype) is not str or doctype not in _SPECS
                or type(name) is not str or not name.strip()):
            raise PermissionError
        for dt, target in ((doctype, name), ('Company', _COMPANY)):
            if frappe.has_permission(dt, ptype='read', doc=target, user=user) is not True:
                raise PermissionError
        doc = frappe.get_doc(doctype, name)
        if (type(doc.doctype) is not str or doc.doctype != doctype
                or type(doc.name) is not str or doc.name != name
                or type(doc.company) is not str or doc.company != _COMPANY
                or frappe.has_permission(doctype, ptype='read', doc=doc, user=user) is not True):
            raise PermissionError
        fields, child_type = _SPECS[doctype]
        meta = frappe.get_meta(doctype)
        output = {'doctype': doctype, 'name': name}
        if identity_only:
            output['company'] = doc.company
        else:
            output.update(_project(doc, meta, fields))
        table = meta.get_field('lines')
        masked = {df.fieldname for df in meta.get_masked_fields()}
        if (table and type(table.permlevel) is int and table.permlevel == 0
                and table.fieldtype == 'Table' and table.options == child_type and 'lines' not in masked):
            rows = doc.get('lines')
            if type(rows) is not list:
                raise PermissionError
            child_meta = frappe.get_meta(child_type)
            output['lines'] = []
            seen = set()
            for row in rows:
                if (type(row.doctype) is not str or row.doctype != child_type
                        or type(row.parent) is not str or row.parent != name
                        or type(row.parenttype) is not str or row.parenttype != doctype
                        or type(row.parentfield) is not str or row.parentfield != 'lines'):
                    raise PermissionError
                if identity_only:
                    if type(row.name) is not str or not row.name.strip() or row.name in seen:
                        raise PermissionError
                    seen.add(row.name)
                    item = {'doctype': row.doctype, 'name': row.name, 'parent': row.parent,
                            'parenttype': row.parenttype, 'parentfield': row.parentfield}
                    if doctype == 'CDC Permit':
                        basis = _project(row, child_meta, {'basis': 'Select'}, parenttype=doctype)
                        if 'basis' not in basis:
                            raise PermissionError
                        item.update(basis)
                    output['lines'].append(item)
                else:
                    output['lines'].append(_project(row, child_meta, _LINE, parenttype=doctype))
        elif identity_only:
            raise PermissionError
        return output
    except Exception:
        pass
    raise PermissionError('Document not permitted') from None
