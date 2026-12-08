import frappe, json

frappe.init(site="erp.example.com", sites_path=".")
frappe.connect()

NEW = "QA品质看板 QA Quality"
OLD_LABEL = "工人品质看板 Worker Quality"

frappe.db.set_value("Page", "worker-quality-dashboard", "title", NEW)

# shortcuts: rename + move right after 质检单
rows = frappe.db.get_all("Workspace Shortcut", filters={"parent": "Quality"},
                         fields=["name", "label", "link_to", "idx"], order_by="idx asc")
labels = [r.label for r in rows]
our = next((r for r in rows if r.link_to == "worker-quality-dashboard" or r.label in (OLD_LABEL, NEW)), None)
target = next((r for r in rows if r.label == "质检单 Quality Inspection"), None)

if our:
    frappe.db.set_value("Workspace Shortcut", our.name, "label", NEW, update_modified=False)
    seq = [r for r in rows if r.name != our.name]
    pos = next((i for i, r in enumerate(seq) if target and r.name == target.name), len(seq) - 1) + 1
    seq.insert(pos, our)
    for i, r in enumerate(seq, 1):
        if r.idx != i:
            frappe.db.set_value("Workspace Shortcut", r.name, "idx", i, update_modified=False)

content = frappe.db.get_value("Workspace", "Quality", "content") or "[]"
blocks = json.loads(content)
for b in blocks:
    if b.get("type") == "shortcut" and b["data"].get("shortcut_name") in (OLD_LABEL, NEW):
        b["data"]["shortcut_name"] = NEW
names = [b["data"].get("shortcut_name") for b in blocks if b.get("type") == "shortcut"]
frappe.db.set_value("Workspace", "Quality", "content", json.dumps(blocks, ensure_ascii=False), update_modified=False)

frappe.db.commit()
frappe.clear_cache()
print("title:", frappe.db.get_value("Page", "worker-quality-dashboard", "title"))
print("order:", [r[0] for r in frappe.db.sql("select label from `tabWorkspace Shortcut` where parent='Quality' order by idx")][:8])
frappe.destroy()
