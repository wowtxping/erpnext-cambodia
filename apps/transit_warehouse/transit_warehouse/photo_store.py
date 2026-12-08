"""Save one photo field without sending the whole form (ErpCamera.savePhotoField).

Canonical copy: scripts/shared_py/photo_store.py. Each app that takes photos
ships an identical copy at its package root (apps are installed
independently); run scripts/sync_shared_js.py after editing.

The phone used to set the field and save the whole form after every photo:
the full document went up, came back, and the form was drawn again. Here only
the field goes up. The document is still saved with ``doc.save()`` on the
server, so permissions, validation and hooks all run as before; the phone then
updates just that field and the document's ``modified`` time.
"""

import frappe
from frappe import _

PHOTO_FIELDTYPES = {"Attach", "Attach Image", "Data", "Small Text", "Text", "Long Text"}


def _check_file_url(file_url, doctype, name):
	"""Only a file the user uploaded, or one already attached to this document."""
	if not (file_url.startswith("/private/files/") or file_url.startswith("/files/")):
		frappe.throw(_("照片地址无效，请重新上传"))
	files = frappe.get_all(
		"File",
		filters={"file_url": file_url},
		fields=["name", "owner", "attached_to_doctype", "attached_to_name"],
		limit=20,
	)
	for f in files:
		if f.owner == frappe.session.user:
			return f
		if f.attached_to_doctype == doctype and f.attached_to_name == name:
			return f
	frappe.throw(_("找不到这张照片，请重新上传"))


@frappe.whitelist(methods=["POST"])
def set_photo_field(doctype, name, fieldname, file_url, child_doctype=None, child_name=None):
	file_url = (file_url or "").strip()
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("write")

	if child_doctype or child_name:
		row = next(
			(r for r in doc.get_all_children() if r.doctype == child_doctype and r.name == child_name),
			None,
		)
		if row is None:
			frappe.throw(_("找不到这一行，请刷新页面后重试"))
	else:
		row = doc

	df = row.meta.get_field(fieldname)
	if not df or df.fieldtype not in PHOTO_FIELDTYPES:
		frappe.throw(_("字段 {0} 不能存照片").format(fieldname))

	f = _check_file_url(file_url, doctype, name)
	row.set(fieldname, file_url)
	doc.save()

	if not f.attached_to_name:
		frappe.db.set_value(
			"File",
			f.name,
			{"attached_to_doctype": doctype, "attached_to_name": name, "attached_to_field": None},
			update_modified=False,
		)
	return {"modified": str(doc.modified), "value": file_url}
