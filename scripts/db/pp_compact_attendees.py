import frappe

frappe.init(site="erp.example.com", sites_path=".")
frappe.connect()
frappe.set_user("Administrator")

pf = frappe.get_doc("Print Format", "QC 产前会记录（毛衫）")
s = pf.html

start = s.find('{% if doc.meeting_attendees %}')
end = s.find('{% endif %}', s.find('</table>', start)) + len('{% endif %}')
assert start > 0 and end > start, "attendee block not found"

new_block = '''{% if doc.meeting_attendees %}
	<div class="sec">参会人及签名 ATTENDEES &amp; SIGNATURES</div>
	<div class="att-grid">
		{% for a in doc.meeting_attendees %}
		<div class="att-card">
			<div class="pos">{{ a.position or "" }}</div>
			<div class="nm">{{ a.attendee_name or "" }}</div>
			<div class="sg">{% if a.signature %}<img src="{{ frappe.utils.get_url() }}{{ a.signature }}">{% endif %}</div>
		</div>
		{% endfor %}
	</div>
	{% endif %}'''

s = s[:start] + new_block + s[end:]

# replace table.att css with card css
import re
s = re.sub(r"table\.att \{[^}]*\}", "", s)
s = re.sub(r"table\.att th, table\.att td \{[^}]*\}", "", s)
s = re.sub(r"table\.att th \{[^}]*\}", "", s)
s = re.sub(r"table\.att td\.c \{[^}]*\}", "", s)
s = re.sub(r"table\.att td\.sig \{[^}]*\}", "", s)
s = re.sub(r"table\.att td\.sig img \{[^}]*\}", "", s)

card_css = """
.att-grid { display:flex; flex-wrap:wrap; gap:6px; page-break-inside:avoid; break-inside:avoid; }
.att-card { width:calc(33.33% - 6px); box-sizing:border-box; border:1px solid #c9d2da; border-radius:4px; padding:4px 7px 3px; }
.att-card .pos { font-size:10.5px; font-weight:700; color:#41505c; line-height:1.25; }
.att-card .nm { font-size:10.5px; color:#333; line-height:1.25; }
.att-card .sg { height:36px; display:flex; align-items:center; }
.att-card .sg img { height:32px; width:auto; max-width:none; }
"""
s = s.replace("</style>", card_css + "</style>")

pf.html = s
pf.save(ignore_permissions=True)
frappe.db.commit()
frappe.clear_cache()
print("att-card:", s.count("att-card"), "| table.att left:", s.count("table.att"))
frappe.destroy()
