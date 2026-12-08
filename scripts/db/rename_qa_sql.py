import frappe, json

frappe.init(site="erp.example.com", sites_path=".")
frappe.connect()

NEW = "QA品质看板 QA Quality"
OLD_LABEL = "工人品质看板 Worker Quality"

frappe.db.set_value("Page", "worker-quality-dashboard", "title", NEW)

rows = frappe.db.get_all("Workspace Shortcut",
                         filters={"parent": "Quality", "link_to": "worker-quality-dashboard"},
                         fields=["name", "label", "idx"])
for r in rows:
    frappe.db.set_value("Workspace Shortcut", r.name, "label", NEW, update_modified=False)
print("shortcut rows:", rows)

content = frappe.db.get_value("Workspace", "Quality", "content") or "[]"
blocks = json.loads(content)
for b in blocks:
    if b.get("type") == "shortcut" and b["data"].get("shortcut_name") in (OLD_LABEL, NEW):
        b["data"]["shortcut_name"] = NEW
names = [b["data"].get("shortcut_name") for b in blocks if b.get("type") == "shortcut"]
print("order before:", names)
frappe.db.set_value("Workspace", "Quality", "content", json.dumps(blocks, ensure_ascii=False), update_modified=False)

frappe.db.commit()
print("page title:", frappe.db.get_value("Page", "worker-quality-dashboard", "title"))
print("labels:", [r[0] for r in frappe.db.sql("select label from `tabWorkspace Shortcut` where parent='Quality' order by idx")])
frappe.destroy()
