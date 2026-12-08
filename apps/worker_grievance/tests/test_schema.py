from __future__ import annotations

import ast
import json
import re
import unittest
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[1]
PACKAGE = APP_ROOT / "worker_grievance"
MODULE = PACKAGE / "worker_grievance"
DOCTYPES = MODULE / "doctype"


def load_doctype(name: str) -> dict:
	return json.loads((DOCTYPES / name / f"{name}.json").read_text(encoding="utf-8"))


class DocTypeSchemaTests(unittest.TestCase):
	def test_grievance_fields_and_anonymity_marker(self):
		doc = load_doctype("worker_grievance")
		fields = {field["fieldname"]: field for field in doc["fields"]}
		for required in (
			"status",
			"category",
			"content",
			"received_on",
			"handler",
			"internal_findings",
			"corrective_action",
			"closed_on",
			"query_code_hash",
			"evidence_count",
		):
			self.assertIn(required, fields)
		self.assertEqual(fields["status"]["options"], "待处理\n调查中\n已解决\n已关闭")
		self.assertEqual(
			fields["category"]["options"],
			"\n工资与福利\n工作时间与加班\n骚扰、歧视与不公平待遇\n职业健康与安全\n贪污与舞弊\n其他",
		)
		self.assertEqual(fields["query_code_hash"]["hidden"], 1)
		self.assertEqual(fields["query_code_hash"]["permlevel"], 1)
		self.assertEqual(fields["query_code_hash"]["unique"], 1)
		self.assertEqual(fields["query_code_hash"]["no_copy"], 1)
		self.assertNotIn("query_code_hash", doc["search_fields"])
		self.assertEqual(doc["autoname"], "WG-.YYYY.-.#####")
		self.assertEqual(doc["track_changes"], 1)

	def test_permissions_are_least_privilege(self):
		for name in ("worker_grievance", "worker_grievance_message"):
			doc = load_doctype(name)
			roles = {row["role"] for row in doc["permissions"]}
			self.assertNotIn("Guest", roles)
			self.assertIn("Compliance Officer", roles)
			compliance = next(
				row for row in doc["permissions"] if row["role"] == "Compliance Officer"
			)
			self.assertEqual(compliance.get("read"), 1)
			self.assertFalse(compliance.get("delete"))
			self.assertFalse(compliance.get("share"))
			# No if_owner or import rules that could re-link records to a session user.
			for row in doc["permissions"]:
				self.assertFalse(row.get("if_owner"))
				self.assertFalse(row.get("import"))

	def test_message_is_a_top_level_doctype(self):
		doc = load_doctype("worker_grievance_message")
		fields = {field["fieldname"]: field for field in doc["fields"]}
		self.assertEqual(fields["grievance"]["options"], "Worker Grievance")
		self.assertEqual(fields["grievance"]["search_index"], 1)
		self.assertEqual(fields["direction"]["options"], "举报人\n合规部门")
		self.assertFalse(doc.get("istable"))
		self.assertEqual(doc["autoname"], "WGM-.YYYY.-.#####")

	def test_settings_is_a_single(self):
		doc = load_doctype("worker_grievance_settings")
		self.assertEqual(doc.get("issingle"), 1)
		fields = {field["fieldname"] for field in doc["fields"]}
		self.assertIn("enabled", fields)
		self.assertIn("lookup_limit_per_minute", fields)
		roles = {row["role"] for row in doc["permissions"]}
		self.assertEqual(roles, {"System Manager"})

	def test_field_order_covers_every_data_field(self):
		for name in (
			"worker_grievance",
			"worker_grievance_message",
			"worker_grievance_settings",
		):
			doc = load_doctype(name)
			ordered = set(doc["field_order"])
			for field in doc["fields"]:
				self.assertIn(field["fieldname"], ordered, f"{name}: {field['fieldname']}")


class ApiContractTests(unittest.TestCase):
	def _whitelisted_functions(self):
		source = (PACKAGE / "api.py").read_text(encoding="utf-8")
		tree = ast.parse(source)
		found = {}
		for node in tree.body:
			if not isinstance(node, ast.FunctionDef):
				continue
			for decorator in node.decorator_list:
				if not isinstance(decorator, ast.Call):
					continue
				target = decorator.func
				if not (isinstance(target, ast.Attribute) and target.attr == "whitelist"):
					continue
				keywords = {kw.arg: ast.literal_eval(kw.value) for kw in decorator.keywords if kw.arg}
				found[node.name] = keywords
		return found

	def test_guest_surface_is_exactly_the_public_flow(self):
		functions = self._whitelisted_functions()
		guest = {name for name, options in functions.items() if options.get("allow_guest")}
		self.assertEqual(
			guest,
			{
				"submit_grievance",
				"track_grievance",
				"post_worker_message",
				"download_attachment",
			},
		)
		for name in guest:
			self.assertEqual(functions[name].get("methods"), ["POST"], name)

	def test_desk_endpoints_are_not_guest_and_are_post_only(self):
		functions = self._whitelisted_functions()
		for name in ("add_compliance_reply", "grievance_stats"):
			self.assertNotIn("allow_guest", functions[name])
			self.assertEqual(functions[name].get("methods"), ["POST"])

	def test_stats_checks_permission(self):
		source = (PACKAGE / "api.py").read_text(encoding="utf-8")
		tree = ast.parse(source)
		for node in tree.body:
			if isinstance(node, ast.FunctionDef) and node.name == "grievance_stats":
				segment = ast.get_source_segment(source, node)
				self.assertIn('has_permission("Worker Grievance", "read"', segment)
				return
		self.fail("grievance_stats not found")


class PublicSurfaceTests(unittest.TestCase):
	def test_page_is_self_contained_and_hardened(self):
		html = (PACKAGE / "www" / "grievance.html").read_text(encoding="utf-8")
		self.assertIn('/assets/worker_grievance/js/grievance.js', html)
		self.assertIn('/assets/worker_grievance/css/grievance.css', html)
		self.assertNotRegex(html, r'(?i)https?://')
		self.assertNotRegex(html, r'(?i)google[-_]analytics|googletagmanager|fonts\.googleapis')
		self.assertIn('name="referrer" content="no-referrer"', html)
		self.assertIn('name="robots" content="noindex', html)
		self.assertIn("</body>", html)

	def test_page_controller_disables_cache_and_sitemap(self):
		source = (PACKAGE / "www" / "grievance.py").read_text(encoding="utf-8")
		self.assertIn("no_cache = 1", source)
		self.assertIn("sitemap = 0", source)

	def test_frontend_never_writes_the_code_to_storage_or_url(self):
		source = (PACKAGE / "public" / "js" / "grievance.js").read_text(encoding="utf-8")
		self.assertNotIn("sessionStorage", source)
		for pattern in ("localStorage.setItem(\"wg_code", "location.search", "?code=", "URLSearchParams"):
			self.assertNotIn(pattern, source)
		# The language preference is the only persisted value.
		self.assertIn('safeStorageSet("wg_lang"', source)

	def test_report_is_desensitized(self):
		source = (
			MODULE / "report" / "worker_grievance_register" / "worker_grievance_register.py"
		).read_text(encoding="utf-8")
		for forbidden in ("g.content", "internal_findings", "corrective_action", "query_code_hash", "attached_to"):
			self.assertNotIn(forbidden, source)
		report = json.loads(
			(
				MODULE / "report" / "worker_grievance_register" / "worker_grievance_register.json"
			).read_text(encoding="utf-8")
		)
		self.assertEqual(report["ref_doctype"], "Worker Grievance")
		self.assertEqual(report["report_type"], "Script Report")
		self.assertEqual(
			{row["role"] for row in report["roles"]}, {"Compliance Officer", "System Manager"}
		)

	def test_no_brand_leak_in_new_app(self):
		for path in APP_ROOT.rglob("*"):
			if not path.is_file() or "tests" in path.parts or "__pycache__" in path.parts:
				continue
			if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".gz", ".zip"}:
				continue
			text = path.read_text(encoding="utf-8", errors="ignore").lower()
			self.assertNotIn("knitwear_", text, str(path))

class InstallContractTests(unittest.TestCase):
	def test_hooks_register_security_headers_and_lifecycle(self):
		source = (PACKAGE / "hooks.py").read_text(encoding="utf-8")
		self.assertIn("worker_grievance.security.apply_public_page_headers", source)
		self.assertIn("install.after_install", source)
		self.assertIn("install.after_migrate", source)

	def test_install_creates_workflow_and_notifications(self):
		source = (PACKAGE / "install.py").read_text(encoding="utf-8")
		for constant in (
			"STATUS_PENDING",
			"STATUS_INVESTIGATING",
			"STATUS_RESOLVED",
			"STATUS_CLOSED",
		):
			self.assertIn(constant, source)
		constants = (PACKAGE / "constants.py").read_text(encoding="utf-8")
		for status in ("待处理", "调查中", "已解决", "已关闭"):
			self.assertIn(status, constants)
		self.assertIn("Worker Grievance Flow", source)
		self.assertIn("NOTIFICATION_SUBJECT_GRIEVANCE", source)
		self.assertIn("SYSTEM_USER", source)
		# Notification bodies must not interpolate report content.
		self.assertNotRegex(source, r"\{\{\s*doc\.(content|internal_findings|corrective_action)")
		# The intake user must never be given a desk role.
		self.assertIn('frappe.db.delete("Has Role"', source)


if __name__ == "__main__":
	unittest.main()
