import json
from datetime import timedelta

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, getdate, now_datetime, today

ALLOWED_ROLES = ("System Manager", "Quality Manager", "Quality Supervisor", "QC Inspector")
WORK_GROUP_ROWS: tuple[tuple[str, ...], ...] = (
	("A", "S", "C", "2", "3"),
	("1", "4", "6", "9", "11"),
	("12", "13", "16", "18", "19", "21"),
	("8", "10", "15", "20"),
	("YX", "SX", "JY", "XT", "SF"),
	("SYM", "FX", "YDJ", "YDC", "JN"),
	("JH", "LF", "GL", "GT", "YF"),
	("XY", "DFHD", "FQ", "JYF", "HX"),
	("HT", "HS", "XR", "BL", "ZCZ"),
)
WORK_GROUPS: tuple[str, ...] = tuple(g for row in WORK_GROUP_ROWS for g in row)

# Card badge -> submitted-today source doctype for the QC Inspector home.
QC_HOME_REPORT_BADGES: tuple[tuple[str, str], ...] = (
	("qc_knitting_patrol_today", "QC Knitting Patrol Report"),
	("qc_linking_patrol_today", "QC Linking Patrol Report"),
	("qc_label_patrol_today", "QC Label Patrol Report"),
	("qc_seam_today", "QC Seam Inspection Report"),
	("qc_linking_light_today", "QC Linking Light Inspection"),
	("qc_wash_sheet_today", "QC Wash Process Sheet"),
	("qc_washing_patrol_today", "QC Washing Patrol Report"),
	("qc_button_pull_today", "QC Button Pull Test Record"),
	("qc_prefinal_today", "QC Pre-Final Inspection"),
	("qc_prefinal_light_today", "QC Pre-Final Light Inspection"),
	("qc_pressing_today", "QC Pressing Measurement Report"),
	("qc_recheck_today", "QC Recheck Report"),
	("qc_final_today", "QC Final Inspection"),
	("qc_packing_tag_today", "QC Packing Tag Audit"),
	("qc_nine_point_today", "QC Nine-Point Test Report"),
	("qc_needle_today", "QC Needle Detection Report"),
	("qc_moisture_today", "QC Garment Moisture Test Report"),
	("qc_special_spot_today", "QC Special Process Spot Check"),
	("qc_special_full_today", "QC Special Process Full Inspection"),
	("qc_panel_today", "QC Panel Inspection Report"),
)

QI_STAGE_BADGES: dict[str, str] = {
	"qi_stage_initial": "首件 Initial",
	"qi_stage_mid": "中期 In-line",
	"qi_stage_prefinal": "预尾期 Prefinal",
	"qi_stage_final": "尾期 Final",
	"qi_stage_knitting": "织机 Knitting",
	"qi_stage_linking": "缝盘 Linking",
	"qi_stage_finishing": "后整 Finishing",
	"qi_stage_panel": "查片报告 Panel Checking",
}


def _guard():
	if frappe.session.user == "Guest":
		frappe.throw(_("登录后才能查看 / Please log in"), frappe.PermissionError)
	if not set(ALLOWED_ROLES) & set(frappe.get_roles(frappe.session.user)):
		frappe.throw(_("没有质量数据权限 / Not permitted"), frappe.PermissionError)
	if not frappe.has_permission("Quality Inspection", "read"):
		frappe.throw(_("没有质检单读取权限 / No permission on Quality Inspection"), frappe.PermissionError)


def _dashboard_date_range(from_date, to_date, period):
	if period in ("today", "week"):
		to_date = getdate(today())
		from_date = to_date if period == "today" else to_date - timedelta(days=to_date.weekday())
	else:
		to_date = getdate(to_date or today())
		from_date = getdate(from_date or add_days(to_date, -6))
	if from_date > to_date:
		from_date, to_date = to_date, from_date
	return from_date, to_date


def _filter_values(value):
	"""Normalise a dashboard filter to a list: accepts a list, a JSON list string or one value."""
	if value in (None, ""):
		return []
	if isinstance(value, str):
		text = value.strip()
		if text.startswith("["):
			try:
				value = json.loads(text)
			except ValueError:
				value = [text]
		else:
			value = [text]
	if not isinstance(value, (list, tuple)):
		value = [value]
	seen = []
	for item in value:
		item = str(item).strip() if item is not None else ""
		if item and item not in seen:
			seen.append(item)
	return seen


# filter key -> SQL expression on `tabQuality Inspection` qi
DASHBOARD_MULTI_FILTERS: tuple[tuple[str, str], ...] = (
	("workshop", "COALESCE(NULLIF(qi.workshop, ''), 'A')"),
	("style", "qi.customer_style"),
	("customer", "qi.customer"),
	("inspector", "qi.qc_inspector"),
)


@frappe.whitelist()
def get_worker_quality_dashboard(
	from_date=None, to_date=None, workshop=None, stage=None, style=None, inspector=None, period=None,
	customer=None,
):
	"""Aggregated style/QC defect performance for the realtime dashboard.

	汇总维度：客人款号 × 客人 × 查货QC
	疵品数 = 疵品件按件号去重、每件取最重等级；疵点数 = 疵点数量合计（QC Defect Log.defect_qty）
	疵点率 = 疵点数 ÷ 样本件数 × 100%，疵品率 = 疵品件数 ÷ 样本件数 × 100%
	组别、款号、客人、质检员均可多选（列表或 JSON 列表），同一项内为“或”，不同项之间为“且”。
	"""
	_guard()

	from_date, to_date = _dashboard_date_range(from_date, to_date, period)

	filters = {"from_date": from_date, "to_date": to_date}
	where = ["qi.docstatus = 1", "qi.report_date BETWEEN %(from_date)s AND %(to_date)s"]
	selected = {
		"workshop": _filter_values(workshop),
		"style": _filter_values(style),
		"customer": _filter_values(customer),
		"inspector": _filter_values(inspector),
	}
	for key, column in DASHBOARD_MULTI_FILTERS:
		if selected[key]:
			where.append(f"{column} IN %({key})s")
			filters[key] = tuple(selected[key])
	if stage:
		where.append("qi.inspection_stage = %(stage)s")
		filters["stage"] = stage
	where_sql = " AND ".join(where)

	rows = frappe.db.sql(
		f"""
		SELECT
			IFNULL(NULLIF(qi.customer_style, ''), '未填写 -') AS customer_style,
			IFNULL(NULLIF(qi.customer, ''), '未填写 -') AS customer,
			COALESCE(NULLIF(qi.workshop, ''), 'A') AS work_group,
			IFNULL(NULLIF(qi.qc_inspector, ''), '未填写 Unassigned') AS qc,
			COUNT(*) AS inspections,
			SUM(IFNULL(qi.lot_qty, 0)) AS inspected,
			SUM(IFNULL(qi.sample_size, 0)) AS sample,
			SUM(IFNULL(d.defect_qty, 0)) AS defects,
			SUM(
				CASE
					WHEN (IFNULL(qi.critical_count, 0) + IFNULL(qi.major_count, 0) + IFNULL(qi.minor_count, 0)) > 0
					THEN (IFNULL(qi.critical_count, 0) + IFNULL(qi.major_count, 0) + IFNULL(qi.minor_count, 0))
					WHEN IFNULL(d.defective_qty, 0) > 0
					THEN d.defective_qty
					ELSE IFNULL(d.defect_qty, 0)
				END
			) AS defective
		FROM `tabQuality Inspection` qi
		LEFT JOIN (
			SELECT
				parent,
				SUM(IFNULL(defect_qty, 0)) AS defect_qty,
				SUM(IFNULL(qty, 0)) AS defective_qty
			FROM `tabQC Defect Log`
			WHERE parent IN (
				SELECT name
				FROM `tabQuality Inspection`
				WHERE docstatus = 1 AND report_date BETWEEN %(from_date)s AND %(to_date)s
			)
			GROUP BY parent
		) d ON d.parent = qi.name
		WHERE {where_sql}
		GROUP BY customer_style, customer, work_group, qc
		ORDER BY defects DESC, sample DESC
		""",
		filters,
		as_dict=True,
	)

	for r in rows:
		r["inspected"] = cint(r["inspected"])
		r["sample"] = cint(r["sample"])
		r["defects"] = cint(r["defects"])
		r["defective"] = cint(r["defective"])
		r["inspections"] = cint(r["inspections"])
		r["rate"] = round(flt(r["defects"]) / r["sample"] * 100, 2) if r["sample"] else 0.0
		r["defective_rate"] = round(flt(r["defective"]) / r["sample"] * 100, 2) if r["sample"] else 0.0

	rows.sort(key=lambda r: (-r["rate"], -r["defects"], -r["sample"], r["customer_style"] or "", r["work_group"] or "", r["qc"] or ""))
	for i, r in enumerate(rows, 1):
		r["rank"] = i

	total_inspected = sum(r["inspected"] for r in rows)
	total_sample = sum(r["sample"] for r in rows)
	total_defects = sum(r["defects"] for r in rows)
	total_defective = sum(r["defective"] for r in rows)
	qc_count = len({r["qc"] for r in rows})

	defect_mix = frappe.db.sql(
		f"""
		SELECT
			IFNULL(qd.code, dl.defect) AS code,
			IFNULL(qd.defect_name_zh, dl.defect) AS name_zh,
			IFNULL(qd.defect_name_en, '') AS name_en,
			IFNULL(qd.defect_name_kh, '') AS name_kh,
			IFNULL(qd.category, '') AS category,
			SUM(IFNULL(dl.defect_qty, 0)) AS qty
		FROM `tabQC Defect Log` dl
		INNER JOIN `tabQuality Inspection` qi ON qi.name = dl.parent
		LEFT JOIN `tabQC Defect` qd ON qd.name = dl.defect
		WHERE {where_sql}
		GROUP BY code, name_zh, name_en, name_kh, category
		ORDER BY qty DESC
		LIMIT 8
		""",
		filters,
		as_dict=True,
	)
	for d in defect_mix:
		d["qty"] = cint(d["qty"])

	return {
		"rows": rows,
		"defect_mix": defect_mix,
		"totals": {
			"inspected": total_inspected,
			"sample": total_sample,
			"defects": total_defects,
			"defective": total_defective,
			"rate": round(total_defects / total_sample * 100, 2) if total_sample else 0.0,
			"defective_rate": round(total_defective / total_sample * 100, 2) if total_sample else 0.0,
			"qc_count": qc_count,
			"inspections": sum(r["inspections"] for r in rows),
		},
		"filters": {
			"from_date": str(from_date),
			"to_date": str(to_date),
			"workshop": selected["workshop"],
			"style": selected["style"],
			"customer": selected["customer"],
			"inspector": selected["inspector"],
			"stage": stage or "",
		},
		"generated_at": now_datetime().strftime("%d-%m-%Y %H:%M:%S"),
	}


@frappe.whitelist()
def get_dashboard_filter_counts(kind, from_date=None, to_date=None, period=None):
	_guard()
	field = {"style": "customer_style", "customer": "customer", "inspector": "qc_inspector", "workshop": "workshop"}.get(kind)
	if not field:
		frappe.throw(_("无效的筛选类型"))

	from_date, to_date = _dashboard_date_range(from_date, to_date, period)
	fields = [field, {"COUNT": "name", "as": "n"}]
	order_by = field + " asc"
	if kind in ("style", "customer"):
		fields.append({"MAX": "report_date", "as": "latest_report_date"})
		order_by = "latest_report_date desc, " + order_by
	groups = frappe.get_list(
		"Quality Inspection",
		filters={"docstatus": 1, "report_date": ["between", [from_date, to_date]]},
		fields=fields,
		group_by=field,
		order_by=order_by,
		limit_page_length=0,
	)
	total = sum(row["n"] for row in groups)
	if kind == "workshop":
		workshop_counts = {}
		for row in groups:
			group = row[field] or "A"
			workshop_counts[group] = workshop_counts.get(group, 0) + row["n"]
		rows = [{"value": group, "n": n} for group, n in workshop_counts.items()]
	else:
		rows = [{"value": row[field], "n": row["n"], "latest_report_date": row.get("latest_report_date")}
			for row in groups if (row[field] or "").strip()]

	return {"rows": rows, "total": total, "from_date": str(from_date), "to_date": str(to_date)}


@frappe.whitelist()
def get_filter_options():
	_guard()
	stages = [
		r[0]
		for r in frappe.db.sql(
			"""SELECT DISTINCT inspection_stage FROM `tabQuality Inspection`
			   WHERE IFNULL(inspection_stage, '') != '' AND docstatus = 1 ORDER BY inspection_stage"""
		)
	]
	return {"workshops": list(WORK_GROUPS), "work_groups": list(WORK_GROUPS), "stages": stages}


@frappe.whitelist()
def get_qc_home_summary():
	"""Return live card badge counts for the QC Inspector mobile home."""
	_guard()
	user = frappe.session.user
	day = today()
	my_draft_count = cint(
		frappe.db.sql(
			"""SELECT COUNT(*) FROM `tabQuality Inspection`
			   WHERE docstatus = 0 AND (owner = %s OR inspected_by = %s)""",
			(user, user),
		)[0][0]
	)
	today_qi_count = cint(
		frappe.db.count("Quality Inspection", {"docstatus": 1, "report_date": day})
	)
	counts: dict[str, int] = {}
	for key, doctype in QC_HOME_REPORT_BADGES:
		if not frappe.db.exists("DocType", doctype) or not frappe.has_permission(doctype, "read"):
			counts[key] = 0
			continue
		counts[key] = cint(frappe.db.count(doctype, {"docstatus": 1, "report_date": day}))
	stage_rows = frappe.db.sql(
		"""SELECT inspection_stage, COUNT(*) AS n
		   FROM `tabQuality Inspection`
		   WHERE docstatus = 1 AND report_date = %s
		   GROUP BY inspection_stage""",
		(day,),
		as_dict=True,
	)
	stage_counts = {row["inspection_stage"]: cint(row["n"]) for row in stage_rows if row.get("inspection_stage")}
	for key, stage in QI_STAGE_BADGES.items():
		counts[key] = stage_counts.get(stage, 0)
	# 「查片报告」卡片 = 质检单查片阶段 + 查片报告单 QC Panel Inspection Report
	counts["qi_stage_panel"] += counts["qc_panel_today"]
	next_day = add_days(day, 1)
	today_meeting_count = cint(
		frappe.db.sql(
			"""SELECT COUNT(*) FROM `tabQuality Meeting`
			   WHERE docstatus = 1
			     AND meeting_datetime >= %s
			     AND meeting_datetime < %s""",
			(f"{day} 00:00:00", f"{next_day} 00:00:00"),
		)[0][0]
	)
	open_task_count = 0
	if frappe.db.exists("DocType", "QC Inspection Task") and frappe.has_permission("QC Inspection Task", "read"):
		open_task_count = cint(
			frappe.db.count(
				"QC Inspection Task",
				{"status": ["in", ["待接单 Open", "进行中 In Progress"]]},
			)
		)
	return {
		"my_draft_count": my_draft_count,
		"today_qi_count": today_qi_count,
		"today_meeting_count": today_meeting_count,
		"today_qc_total": today_qi_count + sum(counts[key] for key, _ in QC_HOME_REPORT_BADGES),
		"open_task_count": open_task_count,
		**counts,
	}
