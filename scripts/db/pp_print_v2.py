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

	<div class="sec">会议记录 MEETING MINUTES</div>
	<div class="minrow">
		<div class="minutes">{{ (doc.meeting_minutes or "").replace("\n", "<br>") }}</div>
		{% if doc.sample_photo %}
		<div class="sphoto">
			<div class="ph-wrap"><img src="{{ frappe.utils.get_url() }}{{ doc.sample_photo }}"></div>
			<div class="cap">样衣 Sample</div>
		</div>
		{% endif %}
	</div>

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
				<td class="sig">{% if a.signature %}<img src="{{ frappe.utils.get_url() }}{{ a.signature }}">{% endif %}</td>
			</tr>
		{% endfor %}
		</tbody>
	</table>
	{% endif %}

	<div class="signs">
		<div class="signbox">
			<div class="lbl">会议主持人 / HOST</div>
			<div class="nm">{{ doc.meeting_host or "" }}</div>
			<div class="img">{% if doc.host_signature %}<img src="{{ frappe.utils.get_url() }}{{ doc.host_signature }}">{% endif %}</div>
			<div class="dt">{% if doc.host_signed_on %}{{ frappe.utils.format_datetime(doc.host_signed_on, "yyyy-MM-dd HH:mm") }}{% endif %}</div>
		</div>
		<div class="signbox">
			<div class="lbl">QC 主管 / QC MANAGER</div>
			<div class="nm">{{ doc.qc_inspector or "" }}</div>
			<div class="img">{% if doc.qc_signature %}<img src="{{ frappe.utils.get_url() }}{{ doc.qc_signature }}">{% endif %}</div>
			<div class="dt">{% if doc.report_date %}{{ frappe.utils.format_date(doc.report_date) }}{% endif %}</div>
		</div>
	</div>

	<div class="foot">打印时间 Printed: {{ frappe.utils.now() }} · 单据 {{ doc.name }}</div>
</div>
"""

CSS = r"""
<style>
.pp { font-size:11.5px; font-family:"Helvetica Neue", Arial, "Noto Sans", "Noto Sans Khmer", sans-serif; color:#1f272e; }
.pp-head { text-align:center; border-bottom:2px solid #1f272e; padding-bottom:6px; margin-bottom:9px; }
.pp-head .co { font-size:14px; font-weight:700; letter-spacing:.3px; }
.pp-head .co-sub { font-size:10.5px; color:#555; margin-top:2px; }
.pp-head .ttl { font-size:15px; font-weight:700; margin-top:6px; letter-spacing:2px; }
table.meta { width:100%; border-collapse:collapse; margin-bottom:8px; }
table.meta th, table.meta td { border:1px solid #c9d2da; padding:4px 6px; vertical-align:top; }
table.meta th { background:#f2f5f8; width:16%; text-align:left; font-weight:600; font-size:10.5px; color:#41505c; }
table.meta td { width:34%; }
.sec { font-size:12px; font-weight:700; margin:8px 0 4px; padding-left:6px; border-left:4px solid #1f4e79; }
.minrow { display:flex; gap:9px; align-items:stretch; page-break-inside:avoid; break-inside:avoid; }
.minutes { flex:1 1 auto; border:1px solid #c9d2da; border-radius:4px; padding:8px 10px; line-height:1.55; font-size:11.5px; }
.sphoto { flex:0 0 148px; width:148px; border:1px solid #c9d2da; border-radius:4px; padding:4px; display:flex; flex-direction:column; }
.sphoto .ph-wrap { flex:1 1 auto; min-height:210px; display:flex; align-items:center; justify-content:center; background:#fafbfc; }
.sphoto .ph-wrap img { max-width:100%; max-height:100%; width:auto; height:auto; object-fit:contain; display:block; }
.sphoto .cap { font-size:9.5px; color:#555; text-align:center; padding-top:3px; }
table.att { width:100%; border-collapse:collapse; page-break-inside:avoid; break-inside:avoid; }
table.att th, table.att td { border:1px solid #c9d2da; padding:5px 7px; vertical-align:middle; }
table.att th { background:#f2f5f8; font-size:10.5px; text-align:center; }
table.att td.c { text-align:center; color:#666; }
table.att td.sig { text-align:center; height:48px; }
table.att td.sig img { height:40px; width:auto; max-width:none; }
.signs { display:flex; gap:16px; margin-top:8px; page-break-inside:avoid; break-inside:avoid; }
.signbox { flex:1; border:1px solid #c9d2da; border-radius:4px; padding:7px 9px; }
.signbox .lbl { font-size:10px; color:#41505c; font-weight:700; letter-spacing:.3px; }
.signbox .nm { font-size:11.5px; margin-top:2px; }
.signbox .img { height:74px; display:flex; align-items:center; }
.signbox .img img { height:70px; width:auto; max-width:none; }
.signbox .dt { font-size:10px; color:#666; }
.foot { margin-top:8px; font-size:9.5px; color:#8a8a8a; text-align:right; }
</style>
"""

pf = frappe.get_doc("Print Format", "QC 产前会记录（毛衫）")
pf.html = HTML + CSS
pf.save(ignore_permissions=True)

# test doc: single photo
d = frappe.get_doc("Quality Inspection", "MAT-QA-2026-00095")
if d.sample_photos and not d.sample_photo:
    d.sample_photo = d.sample_photos[0].photo
    d.save(ignore_permissions=True)

frappe.db.commit()
frappe.clear_cache()
print("html bytes:", len(HTML + CSS), "| sample_photo:", frappe.db.get_value("Quality Inspection", "MAT-QA-2026-00095", "sample_photo"))
frappe.destroy()
