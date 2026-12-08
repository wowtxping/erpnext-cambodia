"""启用 Khmer（km）语言，让用户可以在「我的设置 → 语言」里选择。

选了 km 的用户：通用界面英文，只有 QC 单据显示柬文（见 knitwear_qc/khmer_ui.py）。
"""

import frappe


def execute():
	if frappe.db.exists("Language", "km"):
		frappe.db.set_value("Language", "km", "enabled", 1, update_modified=False)
	else:
		frappe.get_doc(
			{"doctype": "Language", "language_code": "km", "language_name": "ខ្មែរ", "enabled": 1}
		).insert(ignore_permissions=True)
