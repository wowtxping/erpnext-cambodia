"""辅料出库单改为「出库即扣库存，状态在途，签收后已签收」。

旧流程在收货人签收时才扣库存，状态是「待签收」。本补丁：
- 已签收的单据：库存早已扣过，标记 stock_deducted = 1。
- 待签收的单据：货已经出了仓库，按新流程立即扣库存并改为「在途」。
  某张单库存已不够扣时，不扣也不报错，只改为在途、stock_deducted 保持 0，
  等收货人签收时再按旧规则检查并扣减（库存不够会提示）。

可重复执行：只处理仍是「待签收」或 stock_deducted 未标记的已签收单据。
"""

from __future__ import annotations

import frappe

from accessories_management.domain.constants import (
	ISSUE_IN_TRANSIT,
	ISSUE_LEGACY_WAIT_SIGN,
	ISSUE_SIGNED,
)


def execute() -> None:
	if not frappe.db.exists("DocType", "Accessory Issue"):
		return
	if not frappe.db.has_column("Accessory Issue", "stock_deducted"):
		return

	frappe.db.sql(
		"""UPDATE `tabAccessory Issue` SET stock_deducted = 1
		WHERE issue_status = %s AND IFNULL(stock_deducted, 0) = 0""",
		(ISSUE_SIGNED,),
	)

	from accessories_management.accessories_management.doctype.accessory_issue.accessory_issue import (
		_deduct_stock,
	)

	names = frappe.get_all(
		"Accessory Issue",
		filters={"issue_status": ISSUE_LEGACY_WAIT_SIGN},
		pluck="name",
		order_by="creation asc",
	)
	skipped: list[str] = []
	for name in names:
		doc = frappe.get_doc("Accessory Issue", name)
		deducted = 0
		frappe.db.savepoint("issue_deduct_at_dispatch")
		try:
			_deduct_stock(doc)
			deducted = 1
		except Exception:
			frappe.db.rollback(save_point="issue_deduct_at_dispatch")
			frappe.message_log = []
			skipped.append(name)
		frappe.db.set_value(
			"Accessory Issue",
			name,
			{"issue_status": ISSUE_IN_TRANSIT, "stock_deducted": deducted},
			update_modified=False,
		)

	if names:
		print(f"[accessories] 待签收 -> 在途: {len(names)} 张，签收时再扣库存: {len(skipped)} 张 {skipped}")
