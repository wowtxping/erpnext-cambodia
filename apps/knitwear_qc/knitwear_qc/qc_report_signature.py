"""QC 巡检/测试/核查报告：提交前必须有 QC 触屏签名。

前端 `public/js/qc_report_signature.js` 在点「提交」时弹出签名框，签完直接提交；
这里在后台再拦一次，防止绕过前端（API、旧缓存页面等）直接提交没有签名的报告。
"""

# hooks.py 会在加载时导入本模块，所以 frappe 只在函数内导入。
# 所有可提交的车间 QC 报告 DocType（定义在 fixtures/customisations.json）。
# 前端 qc_report_signature.js 的 REPORT_DOCTYPES 必须保持一致（有测试校验）。
REPORT_DOCTYPES = (
	"QC Knitting Patrol Report",
	"QC Linking Patrol Report",
	"QC Label Patrol Report",
	"QC Seam Inspection Report",
	"QC Linking Light Inspection",
	"QC Wash Process Sheet",
	"QC Washing Patrol Report",
	"QC Button Pull Test Record",
	"QC Pre-Final Inspection",
	"QC Pre-Final Light Inspection",
	"QC Pressing Measurement Report",
	"QC Recheck Report",
	"QC Final Inspection",
	"QC Packing Tag Audit",
	"QC Nine-Point Test Report",
	"QC Needle Detection Report",
	"QC Garment Moisture Test Report",
	"QC Panel Inspection Report",
)

# 质检单里的会议记录（旧产前会）用主持人签名，不走 QC 签名
MEETING_RECORD_TYPES = ("产前会 Pre-Production Meeting", "其他会议 Other Meeting")

MISSING_MSG = "请先 QC 触屏签名再提交 / QC signature is required before submit"
INVALID_MSG = "QC 签名文件无效，请重新签名 / Invalid QC signature, please sign again"


def _valid_file_url(url):
	return url.startswith("/files/") or url.startswith("/private/files/")


def require_qc_signature(doc, method=None):
	"""before_submit：没有 QC 签名不能提交，并记录签名人和签名时间。"""
	import frappe

	if doc.doctype == "Quality Inspection" and doc.get("record_type") in MEETING_RECORD_TYPES:
		return

	url = (doc.get("qc_signature") or "").strip()
	if not url:
		frappe.throw(MISSING_MSG, title="需要 QC 签名 / QC Signature Required")
	if not _valid_file_url(url):
		frappe.throw(INVALID_MSG, title="需要 QC 签名 / QC Signature Required")

	meta = frappe.get_meta(doc.doctype)
	if meta.has_field("qc_signed_by"):
		doc.qc_signed_by = frappe.session.user
	if meta.has_field("qc_signed_on"):
		doc.qc_signed_on = frappe.utils.now_datetime()
