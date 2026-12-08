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
labels = {s.label for s in qs.shortcuts}

added = []
for dt, zh in REPORTS:
    if zh in labels:
        continue
    qs.append("shortcuts", {"type": "DocType", "link_to": dt, "label": zh, "doc_view": "List", "color": "grey"})
    added.append(zh)

blocks = json.loads(qs.content or "[]")
if added:
    idx = max([i for i, b in enumerate(blocks) if b.get("type") == "shortcut"], default=len(blocks) - 1) + 1
    new_blocks = [{"id": "ws-header", "type": "header",
                   "data": {"text": '<span class="h4"><b>车间 QC 报告</b></span>', "col": 12}}]
    for dt, zh in REPORTS:
        new_blocks.append({"id": "ws-" + dt.lower().replace(" ", "-"), "type": "shortcut",
                           "data": {"shortcut_name": zh, "col": 3}})
    blocks[idx:idx] = new_blocks
    qs.content = json.dumps(blocks, ensure_ascii=False)

    frappe.flags.in_patch = True
    try:
        qs.save(ignore_permissions=True)
    finally:
        frappe.flags.in_patch = False
    frappe.db.commit()

frappe.clear_cache()
doc = frappe.get_doc("Workspace", "Quality")
print("shortcuts now:", len(doc.shortcuts), "| added:", len(added))
print("report tiles:", len([s for s in doc.shortcuts if s.label in {r[1] for r in REPORTS}]))
frappe.destroy()
