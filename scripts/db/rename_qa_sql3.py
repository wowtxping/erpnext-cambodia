import frappe, json

frappe.init(site="erp.example.com", sites_path=".")
frappe.connect()

NEW = "QA品质看板 QA Quality"
OLD = "工人品质看板 Worker Quality"

frappe.db.sql("update tabPage set title=%s where name=%s", (NEW, "worker-quality-dashboard"))

rows = frappe.db.sql("""select name, label, link_to, idx from `tabWorkspace Shortcut`
                        where parent='Quality' and parentfield='shortcuts' order by idx""", as_dict=True)
our = next((r for r in rows if r.link_to == "worker-quality-dashboard" or r.label in (OLD, NEW)), None)
target = next((r for r in rows if r.label == "质检单 Quality Inspection"), None)

if our:
    frappe.db.sql("update `tabWorkspace Shortcut` set label=%s where name=%s", (NEW, our["name"]))
    seq = [r for r in rows if r["name"] != our["name"]]
    pos = next((i for i, r in enumerate(seq) if target and r["name"] == target["name"]), len(seq) - 1) + 1
    seq.insert(pos, our)
    for i, r in enumerate(seq, 1):
        if r["idx"] != i:
            frappe.db.sql("update `tabWorkspace Shortcut` set idx=%s where name=%s", (i, r["name"]))

content = frappe.db.sql("select content from tabWorkspace where name='Quality'")[0][0] or "[]"
blocks = json.loads(content)
for b in blocks:
    if b.get("type") == "shortcut" and b["data"].get("shortcut_name") in (OLD, NEW):
        b["data"]["shortcut_name"] = NEW
frappe.db.sql("update tabWorkspace set content=%s where name='Quality'", (json.dumps(blocks, ensure_ascii=False),))

frappe.db.commit()
frappe.clear_cache()

print("title:", frappe.db.sql("select title from tabPage where name='worker-quality-dashboard'")[0][0])
print("order:", [r[0] for r in frappe.db.sql("select label from `tabWorkspace Shortcut` where parent='Quality' order by idx")][:8])
frappe.destroy()
