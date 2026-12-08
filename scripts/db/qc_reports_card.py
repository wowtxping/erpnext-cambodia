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
TITLE = "车间检验报告"

qs = frappe.get_doc("Workspace", "Quality")
qs.shortcuts = [s for s in qs.shortcuts if s.label not in ZH and s.label != TITLE]

present = {s.label for s in qs.shortcuts}
for dt, zh in REPORTS:
    if zh not in present:
        qs.append("shortcuts", {"type": "DocType", "link_to": dt, "label": zh, "doc_view": "List"})

blocks = [b for b in json.loads(qs.content or "[]")
          if not (b.get("type") == "shortcut" and b.get("data", {}).get("shortcut_name") in ZH)
          and not (b.get("type") == "card" and b.get("data", {}).get("card_name") == TITLE)
          and b.get("id") != "ws-header"]

names = [b["data"].get("shortcut_name") for b in blocks if b.get("type") == "shortcut"]
ids = [i for i, b in enumerate(blocks) if b.get("type") == "shortcut"]
pos = (names.index("质检单 Quality Inspection") + 1) if "质检单 Quality Inspection" in names else len(ids)
insert_at = ids[pos] if pos < len(ids) else len(blocks)

new = [{"id": "card-workshop", "type": "card",
        "data": {"card_name": TITLE, "col": 4}}]
new += [{"id": "s-" + dt.lower().replace(" ", "-"), "type": "shortcut",
         "data": {"shortcut_name": zh, "col": 3}} for dt, zh in REPORTS]
blocks[insert_at:insert_at] = new
qs.content = json.dumps(blocks, ensure_ascii=False)

frappe.flags.in_patch = True
try:
    qs.save(ignore_permissions=True)
finally:
    frappe.flags.in_patch = False
frappe.db.commit()
frappe.clear_cache()

d = frappe.get_doc("Workspace", "Quality")
print("shortcuts:", len(d.shortcuts))
print("card blocks:", [b["data"] for b in json.loads(d.content) if b.get("type") == "card"])
frappe.destroy()
