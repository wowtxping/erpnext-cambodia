"""签名再压一次（4 级灰度 2 位 PNG，约 2–4 KB）：发货单的发货 / 签收签名，收货单的收货签名。"""

import frappe

from transit_warehouse.domain import rules
from transit_warehouse.shipment import compact_signature

FIELDS = {
	"Transit Shipment": ("sender_signature", "receiver_signature"),
	"Transit Receipt": ("receiver_signature",),
}


def execute():
	for doctype, fields in FIELDS.items():
		if not frappe.db.table_exists(doctype):
			continue
		meta = frappe.get_meta(doctype)
		fields = [f for f in fields if meta.has_field(f)]
		if not fields:
			continue
		for row in frappe.get_all(doctype, fields=["name", *fields]):
			values = {}
			for field in fields:
				data = row.get(field)
				if data and data.startswith(rules.SIGNATURE_PREFIX):
					small = compact_signature(data)
					if small != data:
						values[field] = small
			if values:
				frappe.db.set_value(doctype, row.name, values, update_modified=False)
