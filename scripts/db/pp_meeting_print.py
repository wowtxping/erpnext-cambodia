import frappe

frappe.init(site="erp.example.com", sites_path=".")
frappe.connect()
frappe.set_user("Administrator")

HTML = r"""
<div class="pp">
	<div class="pp-head">
		<div class="co">EXAMPLE KNITWEAR CO., LTD.</div>
		<div class="co-sub">示例针织有限公司</div>
		<div class="ttl">产前会记录 / PRE-PRODUCTION MEETING</div>
	</div>

	<table class="meta">
		<tr>
			<th>会议时间 Meeting Time</th>
			<td>{{ frappe.utils.format_datetime(doc.meeting_datetime, "yyyy-MM-dd HH:mm") if doc.meeting_datetime else "" }}</td>
			<th>会议地点 Venue</th>
			<td>{{ doc.meeting_place or "" }}</td>
		</tr>
		<tr>
			<th>生产单 Production Order</th>
			<td>{{ doc.production_order or "" }}</td>
			<th>客人 Customer</th>
			<td>{{ doc.customer or "" }}</td>
		</tr>
		<tr>
			<th>客人款号 Style</th>
			<td>{{ doc.customer_style or "" }}</td>
			<th>走货数量 Ship Qty</th>
			<td>{{ doc.ship_qty or "" }}</td>
		</tr>
		<tr>
			<th>颜色 Colours</th>
			<td>{{ doc.colours or "" }}</td>
			<th>码数 Sizes</th>
			<td>{{ doc.sizes or "" }}</td>
		</tr>
		<tr>
			<th>款式描述 Style Description</th>
			<td colspan="3">{{ doc.style_desc or "" }}</td>
		</tr>
		<tr>
			<th>会议主持人 Host</th>
			<td colspan="3">{{ doc.meeting_host or "" }}</td>
		</tr>
	</table>

	{% if doc.sample_photos %}
	<div class="sec">样衣照片 SAMPLE PHOTOS</div>
	<div class="photos">
		{% for p in doc.sample_photos %}
		{% if p.photo %}
		<div class="ph">
			<img src="{{ p.photo }}">
			{% if p.caption %}<div class="cap">{{ p.caption }}</div>{% endif %}
		</div>
		{% endif %}
		{% endfor %}
	</div>
	{% endif %}

	<div class="sec">会议记录 MEETING MINUTES</div>
	<div class="minutes">{{ (doc.meeting_minutes or "").replace("\n", "<br>") }}</div>

	{% if doc.meeting_attendees %}
	<div class="sec">参会人及签名 ATTENDEES &amp; SIGNATURES</div>
	<table class="att">
		<thead>
			<tr><th style="width:6%">No.</th><th style="width:34%">职位 Position</th><th style="width:26%">姓名 Name</th><th style="width:34%">签名 Signature</th></tr>
		</thead>
		<tbody>
		{% for a in doc.meeting_attendees %}
			<tr>
				<td class="c">{{ loop.index }}</td>
				<td>{{ a.position or "" }}</td>
				<td>{{ a.attendee_name or "" }}</td>
				<td class="sig">{% if a.signature %}<img src="{{ a.signature }}">{% endif %}</td>
			</tr>
		{% endfor %}
		</tbody>
	</table>
	{% endif %}

	<div class="signs">
		<div class="signbox">
			<div class="lbl">会议主持人 / HOST</div>
			<div class="nm">{{ doc.meeting_host or "" }}</div>
			<div class="img">{% if doc.host_signature %}<img src="{{ doc.host_signature }}">{% endif %}</div>
			<div class="dt">{% if doc.host_signed_on %}{{ frappe.utils.format_datetime(doc.host_signed_on, "yyyy-MM-dd HH:mm") }}{% endif %}</div>
		</div>
		<div class="signbox">
			<div class="lbl">QC 主管 / QC MANAGER</div>
			<div class="nm">{{ doc.qc_inspector or "" }}</div>
			<div class="img">{% if doc.qc_signature %}<img src="{{ doc.qc_signature }}">{% endif %}</div>
			<div class="dt">{% if doc.report_date %}{{ frappe.utils.format_date(doc.report_date) }}{% endif %}</div>
		</div>
	</div>

	<div class="foot">打印时间 Printed: {{ frappe.utils.now() }} · 单据 {{ doc.name }}</div>
</div>
"""

CSS = r"""
<style>
.pp { font-family: "Helvetica Neue", Arial, "Noto Sans", "Noto Sans Khmer", sans-serif; color:#1f272e; font-size:12px; }
.pp-head { text-align:center; border-bottom:2px solid #1f272e; padding-bottom:8px; margin-bottom:12px; }
.pp-head .co { font-size:15px; font-weight:700; letter-spacing:.4px; }
.pp-head .co-sub { font-size:11px; color:#555; margin-top:2px; }
.pp-head .ttl { font-size:16px; font-weight:700; margin-top:8px; letter-spacing:2px; }
table.meta { width:100%; border-collapse:collapse; margin-bottom:10px; }
table.meta th, table.meta td { border:1px solid #c9d2da; padding:5px 7px; vertical-align:top; }
table.meta th { background:#f2f5f8; width:16%; text-align:left; font-weight:600; font-size:11px; color:#41505c; }
table.meta td { width:34%; }
.sec { font-size:12.5px; font-weight:700; margin:14px 0 6px; padding-left:6px; border-left:4px solid #1f4e79; }
.photos { display:flex; flex-wrap:wrap; gap:8px; }
.photos .ph { width:31.5%; border:1px solid #d5dce3; border-radius:4px; padding:4px; }
.photos .ph img { width:100%; height:auto; display:block; }
.photos .cap { font-size:10px; color:#555; padding-top:3px; text-align:center; }
.minutes { border:1px solid #c9d2da; border-radius:4px; padding:10px 12px; min-height:150px; line-height:1.7; white-space:normal; font-size:12px; }
table.att { width:100%; border-collapse:collapse; }
table.att th, table.att td { border:1px solid #c9d2da; padding:6px 8px; vertical-align:middle; }
table.att th { background:#f2f5f8; font-size:11px; text-align:center; }
table.att td.c { text-align:center; color:#666; }
table.att td.sig { text-align:center; height:62px; }
table.att td.sig img { height:52px; width:auto; max-width:none; }
.signs { display:flex; gap:16px; margin-top:16px; }
.signbox { flex:1; border:1px solid #c9d2da; border-radius:4px; padding:8px 10px; }
.signbox .lbl { font-size:10.5px; color:#41505c; font-weight:700; letter-spacing:.3px; }
.signbox .nm { font-size:12px; margin-top:2px; }
.signbox .img { height:92px; display:flex; align-items:center; }
.signbox .img img { height:88px; width:auto; max-width:none; }
.signbox .dt { font-size:10.5px; color:#666; }
.foot { margin-top:14px; font-size:9.5px; color:#8a8a8a; text-align:right; }
</style>
"""

NAME = "QC 产前会记录（毛衫）"
PF = HTML + CSS

if frappe.db.exists("Print Format", NAME):
    pf = frappe.get_doc("Print Format", NAME)
else:
    pf = frappe.new_doc("Print Format")
    pf.name = NAME
pf.doc_type = "Quality Inspection"
pf.print_format_type = "Jinja"
pf.standard = "No"
pf.custom_format = 1
pf.html = PF
pf.disabled = 0
pf.save(ignore_permissions=True)
frappe.db.commit()
frappe.clear_cache()
print("print format:", frappe.db.exists("Print Format", NAME), "| bytes:", len(PF))
frappe.destroy()
