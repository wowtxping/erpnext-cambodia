import frappe

frappe.init(site="erp.example.com", sites_path=".")
frappe.connect()
frappe.set_user("Administrator")

src = frappe.get_doc("Quality Inspection", "MAT-QA-2026-00068")
sig = src.qc_signature
photos = [d.photo for d in (src.defect_log or []) if d.photo][:2]

doc = frappe.new_doc("Quality Inspection")
doc.record_type = "产前会 Pre-Production Meeting"
doc.workflow_state = ""
doc.inspection_type = src.inspection_type
doc.company = src.company
doc.report_date = frappe.utils.today()
doc.meeting_datetime = frappe.utils.now_datetime()
doc.meeting_place = "EXAMPLE 会议室 Meeting Room"
doc.meeting_host = "Zhang Ling"
doc.production_order = src.production_order
doc.customer = src.customer
doc.customer_style = src.customer_style
doc.ship_qty = src.ship_qty or 1200
doc.colours = src.colours
doc.sizes = src.sizes
doc.style_desc = src.style_desc
doc.meeting_minutes = ("1. 确认大货颜色：Ivory / Black，缸差需在同一色卡范围内。\n"
                       "2. 织机：9 针，字码按客批样衣，首件 3 件送 QC 确认。\n"
                       "3. 缝盘锁眼用 Lockstitch，领口对位按客批样衣标记。\n"
                       "4. 车唛位置：主唛居中，洗水唛左侧缝内。\n"
                       "5. 后整：烫衣温度 140℃，包装前全检线头。\n"
                       "6. 交期：2026-12-05 走货，中期验货 11-25。")
for pos, nm in (("QA 主管 QA Manager", "Zhang Xiaoqin"), ("生产主管 Production", "Tan"), ("技术主管 Technical", "Cao Yi")):
    doc.append("meeting_attendees", {"position": pos, "attendee_name": nm, "signature": sig,
                                     "signed_on": frappe.utils.now_datetime()})
for p in photos:
    doc.append("sample_photos", {"photo": p, "caption": "客批样衣 Counter Sample"})
doc.host_signature = sig
doc.host_signed_on = frappe.utils.now_datetime()
doc.insert(ignore_permissions=True)
frappe.db.commit()

html = frappe.get_print("Quality Inspection", doc.name, print_format="QC 产前会记录（毛衫）")
print("doc:", doc.name, "| html chars:", len(html))
for kw in ("EXAMPLE (CAMBODIA)", "PRE-PRODUCTION MEETING", "参加会议", "样衣照片", "会议记录", "参会人及签名"):
    print(kw, "->", kw in html)
print("imgs:", html.count("<img"))
frappe.destroy()
