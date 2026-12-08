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

WS_NAME = "qc-workshop-reports"
WS_TITLE = "车间QC报告"

if not frappe.db.exists("Workspace", WS_NAME):
    shortcuts, content = [], [
        {"id": "wsh", "type": "header", "data": {"text": '<span class="h4"><b>车间 QC 报告</b></span>', "col": 12}}
    ]
    for dt, zh in REPORTS:
        shortcuts.append({
            "type": "DocType",
            "link_to": dt,
            "label": zh,
            "doc_view": "List",
        })
        content.append({"id": "s-" + dt.lower().replace(" ", "-"), "type": "shortcut",
                        "data": {"shortcut_name": zh, "col": 3}})

    ws = frappe.get_doc({
        "doctype": "Workspace",
        "name": WS_NAME,
        "label": WS_TITLE,
        "title": WS_TITLE,
        "module": "Quality Management",
        "public": 1,
        "is_hidden": 0,
        "sequence_id": 9.5,
        "icon": "quality",
        "shortcuts": shortcuts,
        "content": json.dumps(content, ensure_ascii=False),
        "links": [],
    })
    ws.flags.ignore_validate = True
    ws.insert(ignore_permissions=True)
    frappe.db.commit()

# add one entry on the Quality workspace pointing at it
qs = frappe.get_doc("Workspace", "Quality")
if not any(s.link_to == WS_NAME or s.label == WS_TITLE for s in qs.shortcuts):
    qs.append("shortcuts", {"type": "URL", "link_to": "/app/" + WS_NAME, "label": WS_TITLE, "color": "blue"})
    blocks = json.loads(qs.content or "[]")
    idx = max(i for i, b in enumerate(blocks) if b.get("type") == "shortcut") + 1
    blocks.insert(idx, {"id": "ws-" + WS_NAME, "type": "shortcut", "data": {"shortcut_name": WS_TITLE, "col": 4}})
    qs.content = json.dumps(blocks, ensure_ascii=False)
    frappe.flags.in_patch = True
    try:
        qs.save(ignore_permissions=True)
    finally:
        frappe.flags.in_patch = False
    frappe.db.commit()

frappe.clear_cache()
print("workspace:", frappe.db.exists("Workspace", WS_NAME),
      "| shortcuts:", len(frappe.get_doc("Workspace", WS_NAME).shortcuts))
print("quality shortcuts:", [(s.label, s.type) for s in frappe.get_doc("Workspace", "Quality").shortcuts])
frappe.destroy()
