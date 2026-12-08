// QC 巡检报告 / 质检单：检查项目（check_item、检验项目 specification）是预填的数据，不是字段名，Frappe 不会自动翻译。
// 这里给每个报告的检查项目子表加显示格式：用 __() 显示，柬文用户看到 km.csv 里的柬文，
// 其它语言没有对应翻译，显示原文不变。存库的值不变。
(function () {
	"use strict";

	// frappe.format 遇到 docfield.formatter 会直接用它代替默认格式，所以这里自己转义。
	// 存库时 Frappe 会把 & 存成 &amp;，先还原再查翻译；没有翻译就按原样显示。
	function translate_check_item(value, df) {
		if (value === null || value === undefined || value === "") return "";
		const stored = String(value);
		const raw = $("<textarea>").html(stored).text();
		const text = __(raw, null, df && df.parent);
		return text === raw ? stored : frappe.utils.escape_html(text);
	}
	const FIELDS = ["check_item", "specification", "value", "reading_value"];

	function setup(frm) {
		(frm.meta.fields || []).forEach(function (df) {
			if (df.fieldtype !== "Table" || !df.options) return;
			const map = frappe.meta.docfield_map && frappe.meta.docfield_map[df.options];
			FIELDS.forEach(function (fieldname) {
				const field = map && map[fieldname];
				if (field && ["Data", "Link", "Small Text"].includes(field.fieldtype) && field.formatter !== translate_check_item) {
					field.formatter = translate_check_item;
				}
			});
		});
	}

	function bind() {
		// 质检单的检验项目（Quality Inspection Reading）也是预填数据，同样处理
		const doctypes = ((frappe.qc_report_sign && frappe.qc_report_sign.doctypes) || []).concat(["Quality Inspection"]);
		doctypes.forEach(function (doctype) {
			frappe.ui.form.on(doctype, { setup: setup, onload: setup });
		});
	}

	if (window.frappe && frappe.ui && frappe.ui.form) bind();
	else document.addEventListener("DOMContentLoaded", bind);
})();
