"""Internal identifier-only permit preview; not an HTTP or Desk entry point.

Frappe v16.55.2 permissions.py resolves a named ``doc`` via get_lazy_doc and
checks document permissions, including sharing; a DocType-only check is not
sufficient. The loaded document is checked again. Only built-in identifiers
are returned, not DocFields: document permission alone does not establish
field-level access. Synthetic tests do not establish actual site ACL safety.
This is not approved for exposure before real lifecycle and permission review.
"""
import frappe


_COMPANY = "EXAMPLE KNITWEAR CO., LTD."
_PERMIT_TYPES = ("CDC Permit", "OPA Permit")


def read_preview(doctype, name):
    """Return only the named permit's type and identifier, or fail closed."""
    user = getattr(getattr(frappe, "session", None), "user", None)
    if type(user) is not str or not user.strip() or user == "Guest":
        raise PermissionError("Authenticated session required")
    if (type(doctype) is not str or doctype not in _PERMIT_TYPES
            or type(name) is not str or not name.strip()):
        raise ValueError("A named supported permit is required")

    try:
        if not frappe.has_permission(doctype, ptype="read", doc=name, user=user):
            raise PermissionError
        if not frappe.has_permission("Company", ptype="read", doc=_COMPANY, user=user):
            raise PermissionError

        doc = frappe.get_doc(doctype, name)
        doc_doctype, doc_name, company = doc.doctype, doc.name, doc.company
        if (type(doc_doctype) is not str or type(doc_name) is not str or type(company) is not str
                or doc_doctype != doctype or doc_name != name or company != _COMPANY
                or not frappe.has_permission(doctype, ptype="read", doc=doc, user=user)):
            raise PermissionError
    except Exception:
        raise PermissionError("Permit preview not permitted") from None
    return {"doctype": doc_doctype, "name": doc_name}
