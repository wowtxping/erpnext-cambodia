import frappe, json, re

frappe.init(site="erp.example.com", sites_path=".")
frappe.connect()
frappe.set_user("Administrator")

OLD = "工人品质实时看板 Worker Quality Dashboard"
NEW = "QA品质看板 QA Quality"
OLD_LABEL = "工人品质看板 Worker Quality"
NEW_LABEL = "QA品质看板 QA Quality"

paths = [
    "/home/frappe/frappe-bench/apps/knitwear_qc/knitwear_qc/public/js/worker_quality_dashboard.js",
    "/home/frappe/frappe-bench/apps/knitwear_qc/knitwear_qc/qc_dashboards/page/worker_quality_dashboard/worker_quality_dashboard.js",
    "/home/frappe/frappe-bench/assets/knitwear_qc/js/worker_quality_dashboard.js",
]
for p in paths:
    try:
        s = open(p, encoding="utf-8").read()
    except FileNotFoundError:
        print("missing:", p)
        continue
    if OLD in s:
        open(p, "w", encoding="utf-8").write(s.replace(OLD, NEW))
        print("patched:", p)

frappe.db.set_value("Page", "worker-quality-dashboard", "title", NEW)

qs = frappe.get_doc("Workspace", "Quality")
hit = False
for s in qs.shortcuts:
    if s.label in (OLD_LABEL, NEW_LABEL):
        s.label = NEW_LABEL
        hit = True
if not hit:
    qs.append("shortcuts", {"type": "Page", "link_to": "worker-quality-dashboard", "label": NEW_LABEL, "color": "blue"})

blocks = json.loads(qs.content or "[]")
names = [b["data"].get("shortcut_name") for b in blocks if b.get("type") == "shortcut"]
for b in blocks:
    if b.get("type") == "shortcut" and b["data"].get("shortcut_name") in (OLD_LABEL, NEW_LABEL):
        b["data"]["shortcut_name"] = NEW_LABEL
names = [b["data"].get("shortcut_name") for b in blocks if b.get("type") == "shortcut"]
if NEW_LABEL in names and "质检单 Quality Inspection" in names:
    cur = names.index(NEW_LABEL)
    tgt = names.index("质检单 Quality Inspection") + 1
    if cur != tgt:
        ids = [i for i, b in enumerate(blocks) if b.get("type") == "shortcut"]
        blk = blocks.pop(ids[cur])
        ids = [i for i, b in enumerate(blocks) if b.get("type") == "shortcut"]
        blocks.insert(ids[min(tgt, len(ids))], blk)
qs.content = json.dumps(blocks, ensure_ascii=False)

frappe.flags.in_patch = True
try:
    qs.save(ignore_permissions=True)
finally:
    frappe.flags.in_patch = False

frappe.db.commit()
frappe.clear_cache()

q2 = frappe.get_doc("Workspace", "Quality")
print("page title:", frappe.db.get_value("Page", "worker-quality-dashboard", "title"))
print("shortcuts:", [s.label for s in q2.shortcuts])
frappe.destroy()
