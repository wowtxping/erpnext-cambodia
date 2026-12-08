"""质检分组 qc_group：所有质检单 / QC 报告都存 QA组 或 生产组（没有 QA组 属性的都算生产组）。"""

from __future__ import annotations

import importlib
import json
import pathlib
import sys
import types
import unittest
from unittest import mock

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
ROOT = APP_ROOT.parents[1]
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))

from knitwear_qc import qc_group as g  # noqa: E402
from test_qc_form_list import Doc, _stub, mod  # noqa: E402

FIXTURES = ROOT / "fixtures" / "customisations.json"
DOCTYPE_DIR = APP_ROOT / "knitwear_qc" / "qc_dashboards" / "doctype"


def _app_doctype(name):
	slug = name.lower().replace(" ", "_")
	return json.loads((DOCTYPE_DIR / slug / f"{slug}.json").read_text(encoding="utf-8"))


class QcGroupRuleTests(unittest.TestCase):
	def test_rules_match_qc_forms_categories(self):
		qa_stages = {stage for _k, _zh, _en, dt, stage in mod.QA_TYPES if dt == g.QI}
		qa_reports = {dt for _k, _zh, _en, dt, _st in mod.QA_TYPES if dt != g.QI}
		self.assertEqual(set(g.QA_STAGES), qa_stages)
		self.assertEqual(set(g.QA_REPORT_DOCTYPES), qa_reports)
		for _k, _zh, _en, dt, stage in mod.QA_TYPES:
			self.assertEqual(g.group_for(dt, stage), g.QA, dt)
		for _k, _zh, _en, dt, stage in mod.PRODUCTION_TYPES:
			self.assertEqual(g.group_for(dt, stage), g.PRODUCTION, dt)
		listed = {t[3] for t in mod.QA_TYPES + mod.PRODUCTION_TYPES}
		self.assertTrue(listed <= set(g.DOCTYPES))
		# 查片报告（QC Panel Inspection Report）在「查片报告」按钮里，算生产组
		self.assertIn("QC Panel Inspection Report", g.DOCTYPES)
		self.assertEqual(g.group_for("QC Panel Inspection Report"), g.PRODUCTION)

	def test_missing_stage_defaults_to_production(self):
		self.assertEqual(g.group_for(g.QI, None), g.PRODUCTION)
		self.assertEqual(g.group_for(g.QI, ""), g.PRODUCTION)
		self.assertEqual(g.group_for("Anything Else"), g.PRODUCTION)

	def test_set_qc_group_follows_stage(self):
		doc = Doc(doctype=g.QI, inspection_stage="中期 In-line", qc_group=g.PRODUCTION)
		doc.meta = types.SimpleNamespace(has_field=lambda f: f == "qc_group")
		doc.set = doc.__setitem__
		g.set_qc_group(doc)
		self.assertEqual(doc["qc_group"], g.QA)
		doc["inspection_stage"] = "缝盘 Linking"
		g.set_qc_group(doc)
		self.assertEqual(doc["qc_group"], g.PRODUCTION)
		# 字段还没迁移：不动
		other = Doc(doctype="QC Recheck Report")
		other.meta = types.SimpleNamespace(has_field=lambda f: False)
		g.set_qc_group(other)
		self.assertNotIn("qc_group", other)


class QcGroupSchemaTests(unittest.TestCase):
	def _check_field(self, f, name):
		self.assertEqual(f["fieldtype"], "Select", name)
		self.assertEqual(f["options"], g.OPTIONS, name)
		self.assertEqual(f["label"], g.LABEL, name)
		self.assertEqual(f.get("default"), g.PRODUCTION, name)
		self.assertEqual(f.get("read_only"), 1, name)

	def test_fixture_reports_have_field_after_date(self):
		data = json.loads(FIXTURES.read_text(encoding="utf-8"))
		doctypes = {d["name"]: d for d in data["DocType"]}
		for name in g.DOCTYPES:
			if name == g.QI or name in g.SPECIAL_PROCESS_DOCTYPES:
				continue
			names = [f["fieldname"] for f in doctypes[name]["fields"]]
			self.assertEqual(names.count("qc_group"), 1, name)
			self.assertEqual(names[names.index("qc_group") - 1], "report_date", name)
			self._check_field(next(f for f in doctypes[name]["fields"] if f["fieldname"] == "qc_group"), name)
		cf = [c for c in data["Custom Field"] if c["dt"] == g.QI and c["fieldname"] == "qc_group"]
		self.assertEqual(len(cf), 1)
		self.assertEqual(cf[0]["name"], "Quality Inspection-qc_group")
		self._check_field(cf[0], g.QI)

	def test_app_doctypes_have_field(self):
		for name in g.SPECIAL_PROCESS_DOCTYPES:
			meta = _app_doctype(name)
			order = meta["field_order"]
			self.assertEqual(order[order.index("qc_group") - 1], "report_date")
			self._check_field(next(f for f in meta["fields"] if f["fieldname"] == "qc_group"), name)

	def test_hooks_and_patch_are_wired(self):
		hooks = importlib.import_module("knitwear_qc.hooks")
		for name in g.DOCTYPES:
			validate = hooks.doc_events[name]["validate"]
			validate = validate if isinstance(validate, list) else [validate]
			self.assertIn("knitwear_qc.qc_group.set_qc_group", validate, name)
		patches = (APP_ROOT / "knitwear_qc" / "patches.txt").read_text(encoding="utf-8")
		self.assertIn("knitwear_qc.patches.backfill_qc_group", patches.split("[post_model_sync]", 1)[1])


class QcGroupPatchTests(unittest.TestCase):
	def test_backfill_sets_every_doctype(self):
		fake = types.ModuleType("frappe")
		fake.db = mock.Mock()
		fake.db.exists.return_value = True
		fake.db.has_column.return_value = True
		with mock.patch.dict(sys.modules, {"frappe": fake}):
			sys.modules.pop("knitwear_qc.patches.backfill_qc_group", None)
			patch = importlib.import_module("knitwear_qc.patches.backfill_qc_group")
			patch.backfill()
		calls = {c.args[0].split("`")[1][3:]: c.args[1] for c in fake.db.sql.call_args_list}
		self.assertEqual(set(calls), set(g.DOCTYPES))
		self.assertEqual(calls["QC Knitting Patrol Report"], (g.QA,))
		self.assertEqual(calls["QC Special Process Spot Check"], (g.QA,))
		self.assertEqual(calls["QC Recheck Report"], (g.PRODUCTION,))
		self.assertEqual(calls["QC Special Process Full Inspection"], (g.PRODUCTION,))
		qi = calls[g.QI]
		self.assertEqual(set(qi["stages"]), set(g.QA_STAGES))
		self.assertEqual((qi["qa"], qi["prod"]), (g.QA, g.PRODUCTION))
		sys.modules.pop("knitwear_qc.patches.backfill_qc_group", None)


class QcFormListUsesFieldTests(unittest.TestCase):
	def _fake(self):
		fake, _ = _stub()
		fake.get_meta = mock.Mock(return_value=types.SimpleNamespace(has_field=lambda f: f == "qc_group"))
		return fake

	def test_list_filters_by_qc_group(self):
		fake = self._fake()
		with mock.patch.object(mod, "frappe", fake):
			f, _ = mod._filters_for("QC Knitting Patrol Report", None, None, None, None, None, group="qa")
			self.assertIn(["QC Knitting Patrol Report", "qc_group", "=", g.QA], f)
			f, _ = mod._filters_for("QC Recheck Report", None, None, None, None, None, group="production")
			# 生产列表：不是 QA组 的都算（含空值）
			self.assertIn(["QC Recheck Report", "qc_group", "!=", g.QA], f)
			f, _ = mod._filters_for("QC Recheck Report", None, None, None, None, None)
			self.assertNotIn("qc_group", [x[1] for x in f])

		fake.get_list = mock.Mock(return_value=[])
		with mock.patch.object(mod, "frappe", fake):
			mod.get_qc_form_list(group="production")
		for call in fake.get_list.call_args_list:
			dt = call.args[0]
			self.assertIn([dt, "qc_group", "!=", g.QA], call.kwargs["filters"])


if __name__ == "__main__":
	unittest.main()
