import frappe


def ensure_roles():
	for role_name in ("Measurement Manager", "Measurement Operator", "Manufacturing Manager", "Manufacturing User"):
		if not frappe.db.exists("Role", role_name):
			frappe.get_doc({
				"doctype": "Role",
				"role_name": role_name,
				"desk_access": 1,
			}).insert(ignore_permissions=True)


ORDER_FIELDS = {
	"Production Order": [
		{
			"fieldname": "manual_qty",
			"fieldtype": "Check",
			"label": "手动填写数量",
			"insert_after": "qty",
			"default": "1",
			"description": "勾选：总数量手动填写，和客人细数合计的差额记为备用件数。不勾：总数量自动等于客人分PO颜色尺码细数合计。",
		},
		{
			"fieldname": "spare_qty",
			"fieldtype": "Int",
			"label": "备用件数",
			"insert_after": "manual_qty",
			"read_only": 1,
			"no_copy": 1,
			"depends_on": "eval:doc.manual_qty && doc.spare_qty",
			"description": "总数量减客人细数合计",
		},
	]
}


def ensure_order_fields():
	"""Add 手动填写数量 / 备用件数 to the site's custom Production Order DocType."""
	if not frappe.db.exists("DocType", "Production Order"):
		return
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields(ORDER_FIELDS, update=True)


def after_install():
	ensure_order_fields()


def after_migrate():
	ensure_order_fields()
