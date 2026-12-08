import frappe, json

frappe.init(site="erp.example.com", sites_path=".")
frappe.connect()
frappe.set_user("Administrator")

REPORTS = [
    ("QC Knitting Patrol Report", "织机巡检QC报告"),
    ("QC Panel Inspection Report", "查片报告"),
    ("QC Linking Patrol Report", "缝盘巡检QC报告"),
    ("QC Linking Light Inspection", "缝盘照灯报告"),
    ("QC Label Patrol Report", "车唛巡检QC报告"),
    ("QC Washing Patrol Report", "洗水巡检QC报告"),
    ("QC Pre-Final Inspection", "前查QC报告"),
    ("QC Pre-Final Light Inspection", "前查照灯报告"),
    ("QC Pressing Measurement Report", "烫衣度尺报告"),
    ("QC Final Inspection", "总查QC报告"),
    ("QC Packing Tag Audit", "包装挂牌抽查报告"),
    ("QC Needle Detection Report", "检针报告"),
    ("QC Nine-Point Test Report", "九点测试报告"),
    ("QC Garment Moisture Test Report", "服装湿度测试报告"),
]

qs = frappe.get_doc("Workspace", "Quality")

# remove a broken URL shortcut if a previous attempt left one
qs.shortcuts = [s for s in qs.shortcuts if s.type != "URL" or s.label != "车间QC报告"]

existing = {l.link_to for l in qs.links if l.link_type == "DocType"}
if "QC Knitting Patrol Report" not in existing:
    group_idx = max([l.idx for l in qs.links], default=0) + 1
    qs.append("links", {
        "type": "Card Break", "label": "车间QC报告", "link_type": "DocType",
        "link_to": "", "hidden": 0, "is_query_report": 0, "onboard": 0, "dependencies": "",
    })
    qs.links[-1].idx = group_idx
    for i, (dt, zh) in enumerate(REPORTS, 1):
        qs.append("links", {
            "type": "Link", "label": zh, "link_type": "DocType", "link_to": dt,
            "hidden": 0, "is_query_report": 0, "onboard": 0, "dependencies": "",
        })
        qs.links[-1].idx = group_idx + i

    frappe.flags.in_patch = True
    try:
        qs.save(ignore_permissions=True)
    finally:
        frappe.flags.in_patch = False
    frappe.db.commit()

frappe.clear_cache()
links = [(l.type, l.label) for l in frappe.get_doc("Workspace", "Quality").links if l.label == "车间QC报告" or l.link_to in [r[0] for r in REPORTS]]
print("group links:", len(links), links[:3])
print("workspace qc-workshop-reports:", frappe.db.exists("Workspace", "qc-workshop-reports"))
frappe.destroy()
