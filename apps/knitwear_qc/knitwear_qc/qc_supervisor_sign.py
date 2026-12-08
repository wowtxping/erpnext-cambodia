"""质检单主管签名：一次请求完成（签名图 + 签字 + 返回整张单据）。

以前：前端先 upload_file 上传 480×360 JPEG，再调 Server Script「qc_supervisor_sign」，最后 reload_doc，
共三次请求。现在前端用公用签名框（signature_compact.js）把签名压成小 PNG，随本接口一起发；
这里压缩成 2 位灰度 PNG 文件（约 3 KB），写签名字段，并把单据返回给前端直接显示。
权限和检查与 Server Script「QC supervisor sign」一致（那个接口保留，兼容还没刷新的旧页面）。
"""

import frappe

from knitwear_qc.signature_store import is_data_url, save_signature_file

SUPERVISOR_ROLES = ("Quality Manager", "System Manager")


@frappe.whitelist(methods=["POST"])
def supervisor_sign(name, signature):
	user = frappe.session.user
	if not user or user == "Guest":
		frappe.throw("请先登录 / Please log in")
	if not set(SUPERVISOR_ROLES) & set(frappe.get_roles(user)):
		frappe.throw("只有主管可以签名 / Only supervisors can sign", frappe.PermissionError)

	name = (name or "").strip()
	if not name or not frappe.db.exists("Quality Inspection", name):
		frappe.throw("质检单不存在 / Inspection not found")
	doc = frappe.get_doc("Quality Inspection", name)
	if doc.docstatus != 1:
		frappe.throw("只能对已提交的质检单签名 / Only submitted reports can be signed")
	if not is_data_url(signature):
		frappe.throw("签名文件无效 / Invalid signature file")
	try:
		file_url = save_signature_file(
			signature, "qi-supervisor-" + name, attach_to=("Quality Inspection", name, "supervisor_signature")
		)
	except ValueError:
		frappe.throw("签名文件无效 / Invalid signature file")

	signed_on = frappe.utils.now_datetime()
	frappe.db.set_value(
		"Quality Inspection",
		name,
		{"supervisor_signature": file_url, "supervisor_signed_on": signed_on, "supervisor_signed_by": user},
		update_modified=False,
	)
	if frappe.db.exists("DocType", "QC Inspection Task"):
		for task in frappe.get_all("QC Inspection Task", filters={"quality_inspection": name}, pluck="name"):
			frappe.db.set_value("QC Inspection Task", task, "qi_signed", 1, update_modified=False)

	full_name = frappe.db.get_value("User", user, "full_name") or user
	doc.add_comment("Comment", "主管签名 / Supervisor signed: " + full_name)

	return {
		"qc": {"ok": True, "signed_on": str(signed_on), "file_url": file_url},
		"doc": frappe.get_doc("Quality Inspection", name).as_dict(),
	}
