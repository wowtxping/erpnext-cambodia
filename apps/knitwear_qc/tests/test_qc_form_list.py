from __future__ import annotations

import json
import pathlib
import re
import sys
import types
import unittest
from unittest import mock

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))

HOME_JS = APP_ROOT / "knitwear_qc" / "public" / "js" / "qc_inspector_home.js"
PAGE_DIR = APP_ROOT / "knitwear_qc" / "qc_dashboards" / "page" / "qc_forms"


def _stub():
	fake = types.ModuleType("frappe")
	fake.whitelist = lambda *a, **kw: (lambda fn: fn)
	fake._ = lambda m: m
	fake.PermissionError = PermissionError
	fake.session = types.SimpleNamespace(user="qc@example.com")
	fake.get_roles = mock.Mock(return_value=["QC Inspector"])
	fake.has_permission = mock.Mock(return_value=True)
	fake.throw = mock.Mock(side_effect=Exception("thrown"))
	fake.db = mock.Mock()
	fake.db.exists.return_value = True
	fake.db.get_value.return_value = None
	# 默认按「字段还没迁移」处理（不加 qc_group 过滤）；test_qc_group 单独测有字段的情况
	fake.get_meta = mock.Mock(return_value=types.SimpleNamespace(has_field=lambda f: False))
	utils = types.ModuleType("frappe.utils")
	utils.cint = lambda v: int(v or 0)
	import datetime

	utils.getdate = lambda d: d if isinstance(d, datetime.date) else datetime.date.fromisoformat(str(d))
	utils.today = lambda: "2026-12-05"
	fake.utils = utils
	return fake, utils


_fake, _utils = _stub()
with mock.patch.dict(sys.modules, {"frappe": _fake, "frappe.utils": _utils}):
	from knitwear_qc import qc_form_list as mod  # noqa: E402


class Doc(dict):
	__getattr__ = dict.get


def aggregating(get_rows):
	"""Wrap a row-level fake get_list so COUNT / group_by queries work like the database."""

	def get_list(doctype, fields=None, filters=None, or_filters=None, pluck=None, group_by=None, **kw):
		count = [f for f in fields or [] if isinstance(f, dict) and "COUNT" in f]
		if not count:
			return get_rows(doctype, fields=fields, filters=filters, or_filters=or_filters, pluck=pluck, **kw)
		rows = get_rows(doctype, fields=fields, filters=filters, or_filters=or_filters, **kw)
		alias = count[0].get("as", "count")
		keys = [k.strip() for k in (group_by or "").split(",") if k.strip()]
		groups = {}
		for row in rows:
			key = tuple(row.get(k) for k in keys)
			groups[key] = groups.get(key, 0) + 1
		if not keys:
			return [Doc({alias: len(rows)})]
		return [Doc(dict(zip(keys, key)), **{alias: n}) for key, n in groups.items()]

	return get_list


class TestQcFormList(unittest.TestCase):
	def test_groups_match_home_categories(self):
		src = HOME_JS.read_text(encoding="utf-8")
		block = src[src.index("const CATEGORIES = {") : src.index("const CARD_BY_ID")]

		def ids(key):
			m = re.search(key + r": \{.*?cards: \[(.*?)\]", block, re.S)
			return re.findall(r'"([a-z_]+)"', m.group(1))

		self.assertEqual([t[0] for t in mod.QA_TYPES], ids("qa_forms"))
		self.assertEqual([t[0] for t in mod.PRODUCTION_TYPES], ids("prod_forms"))
		self.assertEqual(len(mod.QA_TYPES), 8)
		self.assertEqual(len(mod.PRODUCTION_TYPES), 19)

	def test_page_files(self):
		meta = json.loads((PAGE_DIR / "qc_forms.json").read_text(encoding="utf-8"))
		self.assertEqual(meta["name"], "qc-forms")
		self.assertEqual(meta["module"], "QC Dashboards")
		js = (PAGE_DIR / "qc_forms.js").read_text(encoding="utf-8")
		self.assertIn('frappe.pages["qc-forms"].on_page_load', js)
		self.assertIn("knitwear_qc.qc_form_list.get_qc_form_list", js)
		self.assertIn('frappe.set_route("Form"', js)
		for token in ('label("日期范围", "Date range")', 'label("验货QC", "QC")', 'label("通过状态", "Result")',
				'label("组别", "Group")', "get_qc_form_filter_options", "inspector: s.inspector",
				"verdict: s.verdict", "work_group: s.work_group", "from_date: s.from_date"):
			self.assertIn(token, js)

	def test_list_merges_types_sorted_by_date_and_counts(self):
		data = {
			"Quality Inspection": [
				Doc(name="QI-1", docstatus=1, report_date="2026-12-03", modified="a", report_status="接受",
					qc_inspector="Sokha", supervisor_signature="/s.png", customer="C", customer_style="S1"),
			],
			"QC Knitting Patrol Report": [
				Doc(name="QC-WJ-1", docstatus=0, report_date="2026-12-05", modified="b", verdict="不接受 Reject",
					qc_signed_by=None, owner="u@x", customer="", customer_style="S2"),
			],
		}

		def get_list(doctype, fields=None, filters=None, or_filters=None, pluck=None, **kw):
			docs = data.get(doctype, [])
			stage = [f[3] for f in filters if f[1] == "inspection_stage"]
			if stage and stage[0] != "首件 Initial":
				docs = []
			if pluck:
				return [d.name for d in docs]
			return docs

		fake, _ = _stub()
		fake.get_list = mock.Mock(side_effect=aggregating(get_list))
		with mock.patch.object(mod, "frappe", fake):
			res = mod.get_qc_form_list(group="qa")
		self.assertEqual(res["total"], 2)
		self.assertEqual([r["name"] for r in res["rows"]], ["QC-WJ-1", "QI-1"])
		self.assertEqual(res["rows"][0]["verdict"], "不接受")
		self.assertEqual(res["rows"][0]["inspector"], "u@x")
		self.assertTrue(res["rows"][1]["signed"])
		counts = {t["key"]: t["n"] for t in res["types"]}
		self.assertEqual(counts["initial"], 1)
		self.assertEqual(counts["knitting_patrol"], 1)
		self.assertEqual(counts["label_patrol"], 0)
		self.assertFalse(res["has_more"])

		# row values (verdict / inspector) must never leak into later types' filters
		for call in fake.get_list.call_args_list:
			fields = [f[1] for f in call.kwargs["filters"]]
			self.assertNotIn("verdict", fields)
			self.assertNotIn("report_status", fields)
			self.assertNotIn("qc_inspector", fields)

		with mock.patch.object(mod, "frappe", fake):
			only = mod.get_qc_form_list(group="qa", types='["initial"]', status="unsigned")
		self.assertEqual([r["name"] for r in only["rows"]], ["QI-1"])
		self.assertEqual(only["total"], 1)

	def test_panel_chip_includes_panel_report_doctype(self):
		"""查片报告按钮：质检单「查片报告」阶段 + QC Panel Inspection Report 都要查出来。"""
		data = {
			"Quality Inspection": [
				Doc(name="QI-P1", docstatus=1, report_date="2026-12-02", modified="a", report_status="接受",
					qc_inspector="Sokha", inspection_stage="查片报告 Panel Checking"),
			],
			"QC Panel Inspection Report": [
				Doc(name="QC-CP-2026-0001", docstatus=1, report_date="2026-12-04", modified="b",
					verdict="接受 Accept", qc_signed_by="u@x", owner="u@x", customer_style="S9"),
			],
		}

		def get_list(doctype, fields=None, filters=None, or_filters=None, pluck=None, **kw):
			docs = data.get(doctype, [])
			stage = [f[3] for f in filters if f[1] == "inspection_stage"]
			if stage:
				docs = [d for d in docs if d.get("inspection_stage") == stage[0]]
			return [d.name for d in docs] if pluck else docs

		fake, _ = _stub()
		fake.get_list = mock.Mock(side_effect=aggregating(get_list))
		with mock.patch.object(mod, "frappe", fake):
			res = mod.get_qc_form_list(group="production", types='["panel"]', status="unsigned")
		self.assertEqual([r["name"] for r in res["rows"]], ["QC-CP-2026-0001", "QI-P1"])
		self.assertEqual(res["rows"][0]["doctype"], "QC Panel Inspection Report")
		self.assertEqual(res["rows"][0]["type"], "panel")
		self.assertEqual(res["total"], 2)
		counts = {t["key"]: t["n"] for t in res["types"]}
		self.assertEqual(counts["panel"], 2)
		self.assertEqual(len(res["types"]), len(mod.PRODUCTION_TYPES))
		new = {t["key"]: t["new_doctype"] for t in res["types"]}
		self.assertEqual(new["panel"], "QC Panel Inspection Report")
		self.assertEqual(new["knitting"], "")
		self.assertEqual(new["seam"], "QC Seam Inspection Report")
		page = (PAGE_DIR / "qc_forms.js").read_text(encoding="utf-8")
		self.assertIn("frappe.route_options && frappe.route_options.types", page)
		self.assertIn("frappe.new_doc(dt)", page)

	def test_every_report_doctype_has_a_chip(self):
		"""每种带「质检分组」的 QC 报告都必须能在 QA/生产质检单里按某个类型按钮查到。"""
		from knitwear_qc import qc_group as g

		listed = {dt for t in mod.QA_TYPES + mod.PRODUCTION_TYPES for dt, _st in mod._sources(t[0], t[3], t[4])}
		self.assertEqual(listed, set(g.DOCTYPES))

	def test_status_and_date_filters(self):
		f, _ = mod._filters_for("QC Recheck Report", None, "2026-12-01", "2026-12-05", "unsigned", "ABC")
		self.assertIn(["QC Recheck Report", "docstatus", "=", 1], f)
		self.assertIn(["QC Recheck Report", "supervisor_signature", "is", "not set"], f)
		self.assertIn(["QC Recheck Report", "report_date", ">=", "2026-12-01"], f)
		import datetime

		with mock.patch.object(mod, "today", lambda: "2026-12-05"):
			self.assertEqual(mod._date_range("week"), (datetime.date(2026, 11, 30), datetime.date(2026, 12, 5)))
			self.assertEqual(mod._date_range("all"), (None, None))

	def test_new_filters_verdict_group_inspector(self):
		f, _ = mod._filters_for("Quality Inspection", "首件 Initial", None, None, None, None, "担保", "12", "Sokha")
		self.assertIn(["Quality Inspection", "report_status", "=", "担保"], f)
		self.assertIn(["Quality Inspection", "workshop", "=", "12"], f)
		self.assertIn(["Quality Inspection", "qc_inspector", "=", "Sokha"], f)  # bare value = 查货QC name (old clients)
		f, _ = mod._filters_for("Quality Inspection", None, None, None, None, None, inspector="name:Sokha")
		self.assertIn(["Quality Inspection", "qc_inspector", "=", "Sokha"], f)
		f, _ = mod._filters_for("Quality Inspection", None, None, None, None, None, inspector="user:sokha@x")
		self.assertIn(["Quality Inspection", "qc_inspector", "is", "not set"], f)
		self.assertIn(["Quality Inspection", "owner", "=", "sokha@x"], f)
		# reports have no 组别 and no 担保/待检
		self.assertIsNone(mod._filters_for("QC Recheck Report", None, None, None, None, None, None, "12"))
		self.assertIsNone(mod._filters_for("QC Recheck Report", None, None, None, None, None, "待检"))
		f, _ = mod._filters_for("QC Recheck Report", None, None, None, None, None, "不接受")
		self.assertIn(["QC Recheck Report", "verdict", "=", "不接受 Reject"], f)

		fake, _ = _stub()
		fake.get_list = mock.Mock(return_value=["QC-1"])
		with mock.patch.object(mod, "frappe", fake):
			f, _ = mod._filters_for("QC Recheck Report", None, None, None, None, None, inspector="user:sokha@x")
		self.assertIn(["QC Recheck Report", "name", "in", ["QC-1", "QC-1"]], f)
		first, second = (c.kwargs["filters"] for c in fake.get_list.call_args_list)
		self.assertIn(["QC Recheck Report", "qc_signed_by", "=", "sokha@x"], first)
		self.assertIn(["QC Recheck Report", "qc_signed_by", "is", "not set"], second)
		self.assertIn(["QC Recheck Report", "owner", "=", "sokha@x"], second)
		with mock.patch.object(mod, "frappe", fake):
			# reports store accounts: a bare name never guesses an account
			self.assertIsNone(mod._filters_for("QC Recheck Report", None, None, None, None, None, inspector="Sokha"))
			self.assertIsNone(mod._filters_for("QC Recheck Report", None, None, None, None, None, inspector="name:Sokha"))

	def test_workshop_doctypes_match_schema(self):
		import glob

		have = {"Quality Inspection"}
		fixtures = json.loads((APP_ROOT.parents[1] / "fixtures" / "customisations.json").read_text(encoding="utf-8"))
		schemas = [d for d in fixtures["DocType"]]
		for path in glob.glob(str(APP_ROOT / "knitwear_qc" / "*" / "doctype" / "*" / "*.json")):
			meta = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
			if meta.get("doctype") == "DocType":
				schemas.append(meta)
		listed = {dt for t in mod.QA_TYPES + mod.PRODUCTION_TYPES for dt, _st in mod._sources(t[0], t[3], t[4])}
		for meta in schemas:
			if meta.get("name") in listed and any(f.get("fieldname") == "workshop" for f in meta.get("fields", [])):
				have.add(meta["name"])
		self.assertEqual(set(mod.WORKSHOP_DOCTYPES), have)
		f, _ = mod._filters_for("QC Special Process Spot Check", None, None, None, None, None, None, "12")
		self.assertIn(["QC Special Process Spot Check", "workshop", "=", "12"], f)

	def test_filter_options_counts_inspectors_and_groups(self):
		fake, _ = _stub()
		fake.db.get_value.side_effect = lambda dt, name, field: {"u@x": "Vanna"}.get(name)

		def get_list(doctype, fields=None, filters=None, **kw):
			if doctype == "Quality Inspection":
				docs = [Doc(qc_inspector="Sokha", owner="a", workshop="12"), Doc(qc_inspector="", owner="u@x", workshop="")]
			elif doctype == "QC Knitting Patrol Report":
				docs = [Doc(qc_signed_by="u@x", owner="a")]
			else:
				docs = []
			if any(f[1] == "workshop" and f[2] == "is" for f in filters or []):
				docs = [d for d in docs if d.get("workshop")]
			return docs

		fake.get_list = mock.Mock(side_effect=aggregating(get_list))
		api_stub = types.ModuleType("knitwear_qc.api")
		api_stub.WORK_GROUP_ROWS = (("A", "S"), ("12",))
		with mock.patch.object(mod, "frappe", fake), mock.patch.dict(sys.modules, {"knitwear_qc.api": api_stub}):
			res = mod.get_qc_form_filter_options(group="qa")
		labels = {r["label"]: r["n"] for r in res["inspectors"]}
		self.assertEqual(labels["Sokha"], 4)  # 4 QI stage types each return the same 2 docs
		self.assertEqual(labels["Vanna"], 5)
		values = {r["label"]: r["value"] for r in res["inspectors"]}
		self.assertEqual(values, {"Sokha": "name:Sokha", "Vanna": "user:u@x"})
		self.assertEqual(res["work_group_rows"], [["A", "S"], ["12"]])
		self.assertEqual(res["work_group_counts"]["12"], 4)

	def test_rejects_unknown_group_and_guest(self):
		fake, _ = _stub()
		with mock.patch.object(mod, "frappe", fake):
			with self.assertRaises(Exception):
				mod.get_qc_form_list(group="nope")
		fake.session.user = "Guest"
		with mock.patch.object(mod, "frappe", fake):
			with self.assertRaises(Exception):
				mod.get_qc_form_list(group="qa")


if __name__ == "__main__":
	unittest.main()
