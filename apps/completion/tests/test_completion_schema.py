import json
import pathlib
import sys
import unittest

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))

from completion.domain.workflow import ALL_COMPLETION_ROLES, DEPARTMENTS, WORK_GROUP_ROWS  # noqa: E402

ORDER_JSON = APP_ROOT / "completion" / "completion" / "doctype" / "completion_order" / "completion_order.json"
STAGE_JSON = APP_ROOT / "completion" / "completion" / "doctype" / "completion_order_stage" / "completion_order_stage.json"
ENTRY_JSON = APP_ROOT / "completion" / "completion" / "doctype" / "completion_order_entry" / "completion_order_entry.json"
PRINT_JSON = APP_ROOT / "completion" / "completion" / "print_format" / "completion_order_a4" / "completion_order_a4.json"
PRINT_HTML = APP_ROOT / "completion" / "completion" / "print_format" / "completion_order_a4" / "completion_order_a4.html"
ROLE_JSON = APP_ROOT / "completion" / "fixtures" / "role.json"
FORM_JS = APP_ROOT / "completion" / "completion" / "doctype" / "completion_order" / "completion_order.js"
LIST_JS = APP_ROOT / "completion" / "completion" / "doctype" / "completion_order" / "completion_order_list.js"


class TestCompletionSchema(unittest.TestCase):
	def test_json_files_valid(self):
		order = json.loads(ORDER_JSON.read_text(encoding="utf-8"))
		stage = json.loads(STAGE_JSON.read_text(encoding="utf-8"))
		pf = json.loads(PRINT_JSON.read_text(encoding="utf-8"))
		roles = json.loads(ROLE_JSON.read_text(encoding="utf-8"))

		self.assertEqual(order["name"], "Completion Order")
		self.assertEqual(order["module"], "Completion")
		self.assertEqual(stage["name"], "Completion Order Stage")
		self.assertEqual(stage["istable"], 1)
		stage_fields = {f["fieldname"]: f for f in stage["fields"]}
		self.assertEqual(stage_fields["shipped_qty"]["label"], "出货数")
		self.assertEqual(stage_fields["stock_qty"]["label"], "库存数")
		self.assertEqual(stage_fields["shipped_qty"]["fieldtype"], "Int")
		self.assertEqual(stage_fields["stock_qty"]["fieldtype"], "Int")
		self.assertEqual(stage["field_order"].index("shipped_qty"), stage["field_order"].index("completed_qty") + 1)
		self.assertEqual(stage["field_order"].index("stock_qty"), stage["field_order"].index("shipped_qty") + 1)
		for fname in ("issued_qty", "total_completed_qty", "total_issued_qty", "entry_count"):
			self.assertIn(fname, stage_fields)
		entry = json.loads(ENTRY_JSON.read_text(encoding="utf-8"))
		self.assertEqual(entry["istable"], 1)
		self.assertEqual(entry["name"], "Completion Order Entry")
		entry_fields = {f["fieldname"] for f in entry["fields"]}
		self.assertTrue({"department", "entry_no", "completed_qty", "issued_qty", "order_variance", "prev_variance", "supervisor_signature"} <= entry_fields)
		extra = next(f for f in order["fields"] if f["fieldname"] == "extra_entries")
		self.assertEqual((extra["fieldtype"], extra["options"]), ("Table", "Completion Order Entry"))
		self.assertEqual(pf["doc_type"], "Completion Order")
		self.assertEqual(pf["custom_format"], 1)

		po_field = next(f for f in order["fields"] if f["fieldname"] == "production_order")
		self.assertEqual(po_field.get("unique"), 1)
		self.assertEqual(po_field.get("set_only_once"), 1)

		current_field = next(f for f in order["fields"] if f["fieldname"] == "current_department")
		options = tuple(part for part in current_field["options"].split("\n") if part)
		self.assertEqual(options, DEPARTMENTS)
		self.assertEqual(current_field["fieldtype"], "Select")

		start_field = next(f for f in order["fields"] if f["fieldname"] == "start_department")
		start_options = tuple(part for part in start_field["options"].split("\n") if part)
		self.assertEqual(start_options, DEPARTMENTS)
		self.assertEqual(start_field["fieldtype"], "Select")

		perm_roles = {p["role"]: p for p in order["permissions"]}
		self.assertEqual(set(perm_roles.keys()), set(ALL_COMPLETION_ROLES) | {"System Manager"})
		self.assertEqual(perm_roles["Completion Viewer"].get("read"), 1)
		self.assertFalse(perm_roles["Completion Viewer"].get("write"))
		self.assertEqual(perm_roles["Completion Linking Supervisor"].get("create"), 1)
		self.assertEqual(perm_roles["Completion Linking Supervisor"].get("write"), 1)

		fixture_role_names = {r["role_name"] for r in roles}
		self.assertEqual(fixture_role_names, set(ALL_COMPLETION_ROLES))

	def test_no_brand_name_leak(self):
		self_path = pathlib.Path(__file__).resolve()
		for path in APP_ROOT.rglob("*"):
			if not path.is_file() or path.resolve() == self_path:
				continue
			if "__pycache__" in path.parts or ".git" in path.parts:
				continue
			if path.suffix in {".py", ".js", ".json", ".html", ".toml", ".md", ".txt"}:
				content = path.read_text(encoding="utf-8").lower()
				self.assertNotIn("knitwear_", content, msg=f"Unexpected brand reference in {path}")
	def test_frontend_constants_match_domain(self):
		form_text = FORM_JS.read_text(encoding="utf-8")
		list_text = LIST_JS.read_text(encoding="utf-8")
		print_html = PRINT_HTML.read_text(encoding="utf-8")

		for dept in DEPARTMENTS:
			self.assertIn(f'"{dept}"', form_text)
			self.assertIn(f'"{dept}"', list_text)

		for row in WORK_GROUP_ROWS:
			for grp in row:
				self.assertIn(f'"{grp}"', form_text)

		self.assertIn("@page", print_html)
		self.assertIn("A4 portrait", print_html)
		self.assertIn("出货数", print_html)
		self.assertIn("库存数", print_html)
		self.assertIn("co-shipped-qty", form_text)
		self.assertIn("co-stock-qty", form_text)
		self.assertIn("co-issued-qty", form_text)
		self.assertIn("add_department_entry", form_text)
		self.assertIn("extra_entries", print_html)


if __name__ == "__main__":
	unittest.main()
