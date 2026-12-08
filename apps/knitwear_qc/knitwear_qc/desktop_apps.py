"""Private, per-user shortcut catalog. No site records are modified."""

import frappe

# module, display name, glyph, then permitted landing targets in order.
APPS = {
	"knitwear_qc": ("QC Dashboards", "质量记录", "qc", (("Page", "qc-forms"),)),
	"knitwear_shipping": ("Knitwear Shipping", "出货管理", "shipping", (("Page", "shipping-overview"), ("DocType", "Export Truck Dispatch"))),
	"knitwear_piece_rate": ("Knitwear Piece Rate", "单价审批", "piece-rate", (("DocType", "Style Piece Rate Approval"), ("DocType", "Production Piece Cost"))),
	"completion": ("Completion", "部门完工", "completion", (("DocType", "Completion Order"),)),
	"accessories_management": ("Accessories Management", "辅料管理", "accessories", (("DocType", "Accessory Receipt"),)),
	"yarn_management": ("Yarn Management", "纱线管理", "yarn", (("DocType", "Yarn Record"),)),
	"garment_measurement": ("Garment Measurement", "度尺", "measurement", (("Page", "garment-measurement"),)),
	"transit_warehouse": ("Transit Warehouse", "中转仓", "transit", (("Page", "transit-home"),)),
	"worker_grievance": ("Worker Grievance", "员工申诉", "grievance", (("Page", "worker-grievance-dashboard"), ("DocType", "Worker Grievance"))),
}


def app_shortcuts(bootinfo, installed):
	pages = bootinfo.get("page_info") or {}
	readable = set((bootinfo.get("user") or {}).get("can_read") or ())
	shortcuts = []
	for app, (module, title, glyph, targets) in APPS.items():
		if app not in installed:
			continue
		for kind, target in targets:
			if target in (pages if kind == "Page" else readable):
				shortcuts.append(dict(app=app, title=title, glyph=glyph, module=module, kind=kind, target=target))
				break
	return shortcuts


def extend_bootinfo(bootinfo):
	bootinfo["knitwear_desktop_apps"] = app_shortcuts(bootinfo, set(frappe.get_installed_apps()))
