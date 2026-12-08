import frappe, json

frappe.init(site="erp.example.com", sites_path=".")
frappe.connect()
frappe.set_user("Administrator")

MEETING = "产前会 Pre-Production Meeting"
OTHER = "其他会议 Other Meeting"
NAME = "会议记录 Meeting Minutes"

# 1. allow a second meeting type
cf = frappe.get_doc("Custom Field", {"dt": "Quality Inspection", "fieldname": "record_type"})
opts = "验货 Inspection\n%s\n%s" % (MEETING, OTHER)
if cf.options != opts:
    cf.options = opts
    cf.save(ignore_permissions=True)
    print("record_type options updated")

# 2. query report
SQL = """select
  qi.name as "编号:Link/Quality Inspection:150",
  qi.meeting_datetime as "会议时间:Datetime:140",
  qi.record_type as "类型:Data:150",
  qi.meeting_host as "主持人:Data:110",
  qi.production_order as "生产单:Link/Production Order:140",
  qi.customer as "客人:Data:150",
  qi.customer_style as "款号:Data:110",
  qi.meeting_place as "地点:Data:130"
from `tabQuality Inspection` qi
where qi.record_type in ('产前会 Pre-Production Meeting', '其他会议 Other Meeting') and qi.docstatus < 2
order by qi.meeting_datetime desc, qi.modified desc"""

JS = """
frappe.query_reports["会议记录 Meeting Minutes"] = {
	onload: function (report) {
		report.page.add_inner_button(__("添加会议 Add Meeting"), function () {
			frappe.new_doc("Quality Inspection", { record_type: "产前会 Pre-Production Meeting" });
		});
		report.page.add_inner_button(__("刷新 Refresh"), function () { report.refresh(); });
	},
	formatter: function (value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (column.fieldname === "record_type" && data && data.record_type) {
			var c = data.record_type.indexOf("产前会") >= 0 ? "#1f4e79" : "#7f8c8d";
			value = '<span style="color:' + c + ';font-weight:600">' + data.record_type + "</span>";
		}
		return value;
	}
};
"""

if frappe.db.exists("Report", NAME):
    r = frappe.get_doc("Report", NAME)
else:
    r = frappe.new_doc("Report")
r.report_name = NAME
r.ref_doctype = "Quality Inspection"
r.report_type = "Query Report"
r.is_standard = "No"
r.query = SQL
r.javascript = JS
r.disabled = 0
r.save(ignore_permissions=True)
print("report:", frappe.db.exists("Report", NAME))

# 3. workspace button right after 质检单
qs = frappe.get_doc("Workspace", "Quality")
if not any(s.link_to == NAME for s in qs.shortcuts):
    qs.append("shortcuts", {"type": "Report", "link_to": NAME, "label": "会议记录 Meeting Minutes", "color": "blue"})
    target = next((i for i, s in enumerate(qs.shortcuts) if s.label == "质检单 Quality Inspection"), None)
    if target is not None:
        qs.shortcuts[-1].idx = qs.shortcuts[target].idx
        for i, s in enumerate(qs.shortcuts, 1):
            if s.label != "会议记录 Meeting Minutes":
                s.idx = i if i <= target else i + 1
    blocks = json.loads(qs.content or "[]")
    names = [b["data"].get("shortcut_name") for b in blocks if b.get("type") == "shortcut"]
    if "会议记录 Meeting Minutes" not in names:
        ids = [i for i, b in enumerate(blocks) if b.get("type") == "shortcut"]
        pos = names.index("质检单 Quality Inspection") + 1 if "质检单 Quality Inspection" in names else len(ids)
        blocks.insert(ids[pos], {"id": "ws-meeting-minutes", "type": "shortcut",
                                 "data": {"shortcut_name": "会议记录 Meeting Minutes", "col": 4}})
    qs.content = json.dumps(blocks, ensure_ascii=False)
    frappe.flags.in_patch = True
    try:
        qs.save(ignore_permissions=True)
    finally:
        frappe.flags.in_patch = False

# 4. treat 其他会议 as meeting in the form script
cs = frappe.get_doc("Client Script", "Quality Inspection: pre-production meeting")
s = cs.script
s = s.replace('return frm.doc.record_type === "产前会 Pre-Production Meeting";',
              'return ["产前会 Pre-Production Meeting", "其他会议 Other Meeting"].indexOf(frm.doc.record_type) >= 0;')
cs.script = s
cs.save(ignore_permissions=True)

frappe.db.commit()
frappe.clear_cache()
print("shortcuts:", [x.label for x in frappe.get_doc("Workspace", "Quality").shortcuts][:6])
print("meeting rows:", frappe.db.count("Quality Inspection", {"record_type": MEETING}))
frappe.destroy()
