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
ZH = {r[1] for r in REPORTS}
WS = "workshop-qc-reports"
TITLE = "车间检验报告"

# 1. workspace with the 14 reports
if not frappe.db.exists("Workspace", WS):
    content = [{"id": "h", "type": "header", "data": {"text": '<span class="h4"><b>%s</b></span>' % TITLE, "col": 12}}]
    ws = frappe.new_doc("Workspace")
    ws.name = WS
    ws.label = TITLE
    ws.title = TITLE
    ws.module = "Quality Management"
    ws.public = 1
    ws.is_hidden = 0
    ws.icon = "quality"
    ws.sequence_id = 9.5
    for dt, zh in REPORTS:
        ws.append("shortcuts", {"type": "DocType", "link_to": dt, "label": zh, "doc_view": "List"})
        content.append({"id": "s-" + dt.lower().replace(" ", "-"), "type": "shortcut",
                        "data": {"shortcut_name": zh, "col": 3}})
    ws.content = json.dumps(content, ensure_ascii=False)
    ws.insert(ignore_permissions=True)
    frappe.db.commit()

# 2. one button on Quality, straight after 质检单
qs = frappe.get_doc("Workspace", "Quality")
qs.shortcuts = [s for s in qs.shortcuts if s.label not in ZH]
if not any(s.label == TITLE for s in qs.shortcuts):
    row = frappe.get_doc({
        "doctype": "Workspace Shortcut", "parent": "Quality", "parenttype": "Workspace",
        "parentfield": "shortcuts", "label": TITLE, "type": "URL",
        "link_to": "/app/" + WS, "color": "blue", "doc_view": "List",
    })
    row.db_insert()

blocks = [b for b in json.loads(qs.content or "[]")
          if not (b.get("type") == "shortcut" and b.get("data", {}).get("shortcut_name") in ZH)
          and b.get("id") != "ws-header"]
names = [b["data"].get("shortcut_name") for b in blocks if b.get("type") == "shortcut"]
if TITLE not in names:
    ids = [i for i, b in enumerate(blocks) if b.get("type") == "shortcut"]
    pos = names.index("质检单 Quality Inspection") + 1 if "质检单 Quality Inspection" in names else len(ids)
    blocks.insert(ids[pos], {"id": "ws-" + WS, "type": "shortcut", "data": {"shortcut_name": TITLE, "col": 4}})
qs.content = json.dumps(blocks, ensure_ascii=False)
qs.flags.in_patch = True
frappe.flags.in_patch = True
try:
    qs.save(ignore_permissions=True)
finally:
    frappe.flags.in_patch = False
frappe.db.commit()
frappe.clear_cache()

q2 = frappe.get_doc("Workspace", "Quality")
print("quality shortcuts:", [(s.label, s.type) for s in q2.shortcuts])
print("ws shortcuts:", len(frappe.get_doc("Workspace", WS).shortcuts))
frappe.destroy()
