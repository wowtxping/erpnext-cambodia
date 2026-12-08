import frappe, json

frappe.init(site="erp.example.com", sites_path=".")
frappe.connect()
frappe.set_user("Administrator")
frappe.conf.developer_mode = 1

REPORTS = [
    ("QC Knitting Patrol Report", "织机巡检QC报告", "QC-WJ"),
    ("QC Panel Inspection Report", "查片报告", "QC-CP"),
    ("QC Linking Patrol Report", "缝盘巡检QC报告", "QC-SP"),
    ("QC Linking Light Inspection", "缝盘照灯报告", "QC-SL"),
    ("QC Label Patrol Report", "车唛巡检QC报告", "QC-CM"),
    ("QC Washing Patrol Report", "洗水巡检QC报告", "QC-XS"),
    ("QC Pre-Final Inspection", "前查QC报告", "QC-QC"),
    ("QC Pre-Final Light Inspection", "前查照灯报告", "QC-QL"),
    ("QC Pressing Measurement Report", "烫衣度尺报告", "QC-TY"),
    ("QC Final Inspection", "总查QC报告", "QC-ZC"),
    ("QC Packing Tag Audit", "包装挂牌抽查报告", "QC-BZ"),
    ("QC Needle Detection Report", "检针报告", "QC-JZ"),
    ("QC Nine-Point Test Report", "九点测试报告", "QC-JD"),
    ("QC Garment Moisture Test Report", "服装湿度测试报告", "QC-SD"),
]
ZH = {r[1] for r in REPORTS}

PAGE = "workshop-qc-reports"
TITLE = "车间检验报告"

cards = "".join(
    '<a class="ws-card" href="/app/%s">'
    '<div class="ws-code">%s</div><div class="ws-name">%s</div>'
    "</a>" % (frappe.scrub(dt), code, zh)
    for dt, zh, code in REPORTS
)

html = """
<style>
.ws-wrap{padding:8px 0}
.ws-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:14px}
.ws-card{display:block;padding:18px 16px;border:1px solid var(--border-color,#e2e2e2);border-radius:10px;
 background:var(--card-bg,#fff);text-decoration:none;transition:.15s}
.ws-card:hover{border-color:var(--primary,#2490ef);box-shadow:0 2px 10px rgba(0,0,0,.08);text-decoration:none}
.ws-code{font-size:12px;color:var(--text-muted,#8d99a6);letter-spacing:.5px;margin-bottom:6px}
.ws-name{font-size:15px;font-weight:600;color:var(--text-color,#1f272e)}
</style>
<div class="ws-wrap"><div class="ws-grid">%s</div></div>
""" % cards

roles = [{"role": r} for r in ["System Manager", "General Manager", "Quality Manager"]]
roles += [{"role": dt_role} for dt_role in
          ["QC织机巡检", "QC查片", "QC缝盘巡检", "QC缝盘照灯", "QC车唛巡检", "QC洗水巡检",
           "QC前查", "QC前查照灯", "QC烫衣度尺", "QC总查", "QC包装挂牌抽查", "QC检针",
           "QC九点测试", "QC服装湿度测试"]]

if frappe.db.exists("Page", PAGE):
    p = frappe.get_doc("Page", PAGE)
else:
    p = frappe.new_doc("Page")
    p.page_name = PAGE
    p.title = TITLE
    p.module = "Quality Management"
    p.standard = "No"
    p.icon = "quality"
p.page_html = html
p.roles = []
for r in roles:
    p.append("roles", r)
p.save(ignore_permissions=True)

# Quality workspace: drop the 14 tiles + header, add one Page shortcut next to 质检单
qs = frappe.get_doc("Workspace", "Quality")
qs.shortcuts = [s for s in qs.shortcuts if s.label not in ZH and s.link_to not in {r[0] for r in REPORTS}]

if not any(s.label == TITLE for s in qs.shortcuts):
    idx = next((i for i, s in enumerate(qs.shortcuts) if s.label == "质检单 Quality Inspection"), len(qs.shortcuts) - 1)
    qs.append("shortcuts", {"type": "Page", "link_to": PAGE, "label": TITLE, "color": "blue"})
    qs.shortcuts[-1].idx = idx + 2
    for i, s in enumerate(qs.shortcuts, 1):
        if s.label != TITLE:
            s.idx = i if i <= idx + 1 else i

blocks = [b for b in json.loads(qs.content or "[]")
          if b.get("type") != "header" or b.get("id") != "ws-header"]
blocks = [b for b in blocks if not (b.get("type") == "shortcut" and b.get("data", {}).get("shortcut_name") in ZH)]
names = [b.get("data", {}).get("shortcut_name") for b in blocks if b.get("type") == "shortcut"]
if TITLE not in names:
    pos = names.index("质检单 Quality Inspection") + 1 if "质检单 Quality Inspection" in names else len(names)
    ids = [i for i, b in enumerate(blocks) if b.get("type") == "shortcut"]
    blocks.insert(ids[pos], {"id": "ws-" + PAGE, "type": "shortcut", "data": {"shortcut_name": TITLE, "col": 4}})
qs.content = json.dumps(blocks, ensure_ascii=False)

frappe.flags.in_patch = True
try:
    qs.save(ignore_permissions=True)
finally:
    frappe.flags.in_patch = False
frappe.db.commit()
frappe.clear_cache()

d = frappe.get_doc("Workspace", "Quality")
print("quality shortcuts:", [s.label for s in d.shortcuts])
print("page:", frappe.db.exists("Page", PAGE), "| html len:", len(frappe.db.get_value("Page", PAGE, "page_html") or ""))
frappe.destroy()
