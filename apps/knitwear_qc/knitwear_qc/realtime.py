import frappe

DASHBOARD_EVENT = "qc_dashboard_update"


def _publish():
	try:
		frappe.publish_realtime(
			event=DASHBOARD_EVENT,
			message={"doctype": "Quality Inspection", "ts": frappe.utils.now()},
			doctype="Quality Inspection",
		)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "qc dashboard realtime publish failed")


def notify_update(doc=None, method=None):
	"""Queue a dashboard ping that fires only after the transaction commits."""
	if (
		method in ("on_trash", "on_cancel")
		and doc
		and doc.get("doctype") == "Quality Inspection"
		and doc.get("name")
	):
		if frappe.db.exists("DocType", "QC Inspection Task"):
			for task_name in frappe.get_all(
				"QC Inspection Task",
				filters={"quality_inspection": doc.get("name")},
				pluck="name",
			):
				frappe.db.set_value(
					"QC Inspection Task",
					task_name,
					{"quality_inspection": None, "status": "待接单 Open", "qi_signed": 0},
				)
	try:
		frappe.db.after_commit.add(_publish)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "qc dashboard realtime notify failed")
