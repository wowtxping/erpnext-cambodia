from __future__ import annotations

import json
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

APP_ROOT = Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))


class WorkerGrievanceFixTests(unittest.TestCase):
	def test_schema_has_search_indexes(self):
		schema_path = (
			APP_ROOT
			/ "worker_grievance"
			/ "worker_grievance"
			/ "doctype"
			/ "worker_grievance"
			/ "worker_grievance.json"
		)
		doc = json.loads(schema_path.read_text(encoding="utf-8"))
		fields = {f["fieldname"]: f for f in doc["fields"]}
		for fieldname in ("received_on", "status", "category"):
			self.assertEqual(fields[fieldname].get("search_index"), 1, fieldname)

	def test_evidence_map_for_uses_single_in_query(self):
		sql_calls = []

		def fake_sql(query, params=None, as_dict=False):
			sql_calls.append((query, params))
			return [
				{
					"name": "FILE-1",
					"file_name": "a.jpg",
					"file_size": 123,
					"file_type": "JPG",
					"attached_to_name": "WGM-1",
				}
			]

		from worker_grievance import attachments

		fake_frappe = types.SimpleNamespace(db=types.SimpleNamespace(sql=fake_sql))
		with patch.object(attachments, "frappe", fake_frappe):
			result = attachments.evidence_map_for("Worker Grievance Message", ["WGM-1", "WGM-2", "WGM-1"])

		self.assertEqual(len(sql_calls), 1)
		self.assertIn("attached_to_doctype = %s", sql_calls[0][0])
		self.assertIn("attached_to_name in %s", sql_calls[0][0].lower())
		self.assertEqual(len(result["WGM-1"]), 1)
		self.assertEqual(result["WGM-1"][0]["id"], "FILE-1")
		self.assertEqual(result["WGM-2"], [])

	def test_ensure_desktop_icon_uses_module_and_handles_zero(self):
		from worker_grievance import install

		saved = []
		icon_doc = types.SimpleNamespace(
			data={
				"label": install.WORKSPACE_NAME,
				"icon_type": "Link",
				"link_type": "Workspace Sidebar",
				"link_to": install.MODULE_NAME,
				"link": "",
				"app": install.APP_NAME,
				"icon": "shield",
				"bg_color": "blue",
				"hidden": 0,
				"standard": 0,
			},
			flags=types.SimpleNamespace(),
			get=lambda k: icon_doc.data.get(k),
			set=lambda k, v: icon_doc.data.__setitem__(k, v),
			save=lambda **kw: saved.append(True),
		)

		fake_frappe = types.SimpleNamespace(
			db=types.SimpleNamespace(
				exists=lambda dt, name=None: True if name is None else install.WORKSPACE_NAME
			),
			get_doc=lambda dt, name: icon_doc,
		)
		with patch.object(install, "frappe", fake_frappe):
			install.ensure_desktop_icon()

		# Should not save again when integer 0 fields match 0
		self.assertEqual(saved, [])
		self.assertEqual(icon_doc.data["link_to"], install.MODULE_NAME)

	def test_register_and_stats_use_sargable_dates_and_message_count(self):
		register_py = (
			APP_ROOT
			/ "worker_grievance"
			/ "worker_grievance"
			/ "report"
			/ "worker_grievance_register"
			/ "worker_grievance_register.py"
		).read_text(encoding="utf-8")
		self.assertIn("g.message_count", register_py)
		self.assertNotIn("select count(*) from `tabWorker Grievance Message`", register_py.lower())
		self.assertIn("g.received_on >= %s", register_py)
		self.assertIn("g.received_on < %s", register_py)
		self.assertNotIn("date(g.received_on) >=", register_py)

		api_py = (APP_ROOT / "worker_grievance" / "api.py").read_text(encoding="utf-8")
		self.assertIn("g.received_on >= %s", api_py)
		self.assertIn("g.received_on < %s", api_py)
		self.assertNotIn("date(g.received_on) >=", api_py)

	def test_frontend_bug_fixes_present(self):
		grievance_js = (APP_ROOT / "worker_grievance" / "public" / "js" / "grievance.js").read_text(encoding="utf-8")
		self.assertIn('link.download = fileName', grievance_js)
		self.assertIn('state.codeSaved = true', grievance_js)
		self.assertIn('#wg-success-error', grievance_js)

		form_js = (
			APP_ROOT
			/ "worker_grievance"
			/ "worker_grievance"
			/ "doctype"
			/ "worker_grievance"
			/ "worker_grievance.js"
		).read_text(encoding="utf-8")
		self.assertIn('frm.doc.status !== "已关闭"', form_js)
		self.assertIn('dialog.get_primary_btn().prop("disabled", false)', form_js)
		self.assertIn('"File"', form_js)


if __name__ == "__main__":
	unittest.main()
