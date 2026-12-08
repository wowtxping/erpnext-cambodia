"""把已保存的发货单签名（手机原图，常 1000px+）裁边压缩到 ≤480×240 灰度 PNG。"""

import frappe

from transit_warehouse.domain import rules
from transit_warehouse.shipment import compact_signature


def execute():
	if not frappe.db.table_exists("Transit Shipment"):
		return
	for row in frappe.get_all("Transit Shipment", fields=["name", "sender_signature", "receiver_signature"]):
		values = {}
		for field in ("sender_signature", "receiver_signature"):
			data = row.get(field)
			if data and data.startswith(rules.SIGNATURE_PREFIX):
				small = compact_signature(data)
				if small != data:
					values[field] = small
		if values:
			frappe.db.set_value("Transit Shipment", row.name, values, update_modified=False)
