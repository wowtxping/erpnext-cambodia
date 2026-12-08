"""停用一次性签收链接：作废所有已发出的令牌（摘要、有效期、加密明文）。"""

import frappe


def execute():
	if not frappe.db.table_exists("Transit Shipment"):
		return
	frappe.db.sql("UPDATE `tabTransit Shipment` SET sign_token_hash = NULL, sign_expires = NULL")
	frappe.db.delete("__Auth", {"doctype": "Transit Shipment", "fieldname": "sign_token"})
