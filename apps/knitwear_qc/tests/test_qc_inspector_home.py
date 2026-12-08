from __future__ import annotations

import pathlib
import sys
import types
import unittest
from unittest import mock

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))

HOOKS_PY = APP_ROOT / "knitwear_qc" / "hooks.py"
HOME_JS = APP_ROOT / "knitwear_qc" / "public" / "js" / "qc_inspector_home.js"


def _make_frappe_stub():
	fake_frappe = types.ModuleType("frappe")
	fake_frappe.whitelist = lambda *a, **kw: (lambda fn: fn)
	fake_frappe._ = lambda msg: msg
	fake_frappe.PermissionError = PermissionError
	fake_frappe.session = types.SimpleNamespace(user="qc@example.com")
	fake_frappe.get_roles = mock.Mock(return_value=["QC Inspector"])
	fake_frappe.has_permission = mock.Mock(return_value=True)
	fake_frappe.throw = mock.Mock(side_effect=PermissionError("forbidden"))
	fake_frappe.db = mock.Mock()

	fake_utils = types.ModuleType("frappe.utils")
	fake_utils.add_days = lambda d, n: d
	fake_utils.cint = lambda v: int(v or 0)
	fake_utils.flt = lambda v: float(v or 0)
	fake_utils.getdate = lambda d: d
	fake_utils.now_datetime = mock.Mock()
	fake_utils.today = mock.Mock(return_value="2026-11-30")
	fake_frappe.utils = fake_utils
	return fake_frappe, fake_utils


_stub_frappe, _stub_utils = _make_frappe_stub()
with mock.patch.dict(sys.modules, {"frappe": _stub_frappe, "frappe.utils": _stub_utils}):
	from knitwear_qc import api as api_mod  # noqa: E402


class TestQcInspectorHome(unittest.TestCase):
	def test_hooks_registers_qc_inspector_home_in_app_include_js(self):
		hooks_src = HOOKS_PY.read_text(encoding="utf-8")
		self.assertIn('"/assets/knitwear_qc/js/qc_inspector_home.js?v=12"', hooks_src)

	def test_js_contains_expected_groups_cards_routes_and_responsive_rules(self):
		src = HOME_JS.read_text(encoding="utf-8")

		expected_tokens_in_order = [
			'id: "qa"',
			'zh: "QA组"',
			'id: "start"',
			'zh: "开始验货"',
			'id: "qi"',
			'zh: "QA质检单"',
			'category: "qa_forms"',
			'id: "meeting"',
			'zh: "产前会"',
			'id: "initial"',
			'zh: "首件"',
			'filters: { inspection_stage: "首件 Initial" }',
			'id: "inline"',
			'zh: "中期"',
			'id: "prefinal"',
			'zh: "预尾期"',
			'id: "final"',
			'zh: "尾期"',
			'id: "knitting_patrol"',
			'route: ["List", "QC Knitting Patrol Report"]',
			'id: "linking_patrol"',
			'route: ["List", "QC Linking Patrol Report"]',
			'id: "label_patrol"',
			'route: ["List", "QC Label Patrol Report"]',
			'id: "qa_dashboard"',
			'zh: "QA品质实时看板"',
			'route: ["worker-quality-dashboard"]',
			'id: "prod"',
			'zh: "生产组"',
			'id: "prod_forms"',
			'zh: "生产质检单"',
			'category: "prod_forms"',
			'id: "knitting"',
			'zh: "织机"',
			'filters: { inspection_stage: "织机 Knitting" }',
			'id: "linking"',
			'zh: "缝盘"',
			'id: "finishing"',
			'zh: "后整"',
			'id: "panel"',
			'badge_key: "qi_stage_panel"',
			'filters: { types: "panel" }',
			'id: "seam"',
			'zh: "查缝报告"',
			'route: ["List", "QC Seam Inspection Report"]',
			'id: "linking_light"',
			'zh: "挑撞照灯报告"',
			'route: ["List", "QC Linking Light Inspection"]',
			'id: "wash_sheet"',
			'route: ["List", "QC Wash Process Sheet"]',
			'id: "washing_patrol"',
			'route: ["List", "QC Washing Patrol Report"]',
			'id: "button_pull"',
			'route: ["List", "QC Button Pull Test Record"]',
			'id: "prefinal_qc"',
			'route: ["List", "QC Pre-Final Inspection"]',
			'id: "prefinal_light"',
			'route: ["List", "QC Pre-Final Light Inspection"]',
			'id: "pressing"',
			'route: ["List", "QC Pressing Measurement Report"]',
			'id: "recheck"',
			'route: ["List", "QC Recheck Report"]',
			'id: "final_qc"',
			'route: ["List", "QC Final Inspection"]',
			'id: "packing_tag"',
			'route: ["List", "QC Packing Tag Audit"]',
			'id: "nine_point"',
			'route: ["List", "QC Nine-Point Test Report"]',
			'id: "needle"',
			'route: ["List", "QC Needle Detection Report"]',
			'id: "moisture"',
			'route: ["List", "QC Garment Moisture Test Report"]',
		]
		last_pos = -1
		for token in expected_tokens_in_order:
			pos = src.find(token)
			self.assertNotEqual(pos, -1, msg=f"Missing token {token}")
			self.assertGreater(pos, last_pos, msg=f"Out-of-order token {token}")
			last_pos = pos

		self.assertIn("frappe.qc.open_start()", src)
		self.assertNotIn("is-hero", src)
		self.assertNotIn("is-wide", src)
		self.assertIn('frappe.user_roles.includes("QC Inspector")', src)
		self.assertIn("isQualityWorkspace()", src)
		self.assertIn("frappe.route_options = Object.assign({}, card.filters);", src)
		self.assertIn("@media (max-width: 1366px)", src)
		self.assertIn("@media (max-width: 991px)", src)
		self.assertIn(".qc-home-groups", src)
		self.assertIn("grid-template-columns: repeat(2, minmax(0, 1fr))", src)
		self.assertIn("#qc-home-grid-root {\n\tdisplay: none;\n}", src)
		self.assertIn('$("body").removeClass("qc-home-active");', src)
		self.assertIn('$("#qc-home-grid-root").remove();', src)

	def test_categories_split_qa_forms_and_production_forms(self):
		import re

		src = HOME_JS.read_text(encoding="utf-8")
		block = src[src.index("const CATEGORIES = {") : src.index("const CARD_BY_ID")]

		def ids(key):
			m = re.search(key + r": \{.*?cards: \[(.*?)\]", block, re.S)
			self.assertIsNotNone(m, key)
			return re.findall(r'"([a-z_]+)"', m.group(1))

		qa = ids("qa_forms")
		prod = ids("prod_forms")
		self.assertEqual(
			qa,
			["initial", "inline", "prefinal", "final", "knitting_patrol", "linking_patrol", "label_patrol", "special_spot"],
		)
		self.assertFalse(set(qa) & set(prod))
		groups = src[: src.index("const CATEGORIES")]
		all_ids = re.findall(r'\n\t\t\t\t\tid: "([a-z_]+)"', groups)
		form_ids = [
			i for i in all_ids if i not in {"start", "qi", "meeting", "qa_dashboard", "prod_forms"}
		]
		# every QC form card on the home lands in exactly one category
		self.assertEqual(sorted(form_ids), sorted(qa + prod))
		self.assertIn('zh: "QA质检单"', block)
		self.assertIn('zh: "生产质检单"', block)
		self.assertIn('route: ["qc-forms", "qa"]', src)
		self.assertIn('route: ["qc-forms", "production"]', src)
		self.assertNotIn('zh: "质检单"', src)

	def test_get_qc_home_summary_returns_counts_with_and_without_task_permission(self):
		fake_frappe, _ = _make_frappe_stub()
		stage_rows = [{"inspection_stage": st, "n": 3} for st in api_mod.QI_STAGE_BADGES.values()]
		fake_frappe.db.sql.side_effect = [[(4,)], stage_rows, [(7,)]]
		fake_frappe.db.exists.return_value = True
		fake_frappe.db.count.return_value = 3
		fake_frappe.has_permission.return_value = True

		with mock.patch.object(api_mod, "frappe", fake_frappe):
			res = api_mod.get_qc_home_summary()

		self.assertEqual(res["my_draft_count"], 4)
		self.assertEqual(res["today_qi_count"], 3)
		self.assertEqual(res["today_meeting_count"], 7)
		self.assertEqual(res["open_task_count"], 3)
		self.assertEqual(res["today_qc_total"], 3 + 20 * 3)
		self.assertEqual(res["qc_seam_today"], 3)
		self.assertEqual(res["qi_stage_initial"], 3)
		# 查片报告卡片 = 质检单查片阶段 3 + QC Panel Inspection Report 3
		self.assertEqual(res["qi_stage_panel"], 6)
		self.assertEqual(res["qc_panel_today"], 3)
		self.assertEqual(len(res), 5 + 20 + 8)

		fake_frappe2, _ = _make_frappe_stub()
		stage_rows2 = [{"inspection_stage": st, "n": 5} for st in api_mod.QI_STAGE_BADGES.values()]
		fake_frappe2.db.sql.side_effect = [[(2,)], stage_rows2, [(0,)]]
		fake_frappe2.db.exists.return_value = True
		fake_frappe2.db.count.return_value = 5
		fake_frappe2.has_permission.side_effect = lambda dt, ptype="read": dt != "QC Inspection Task"

		with mock.patch.object(api_mod, "frappe", fake_frappe2):
			res2 = api_mod.get_qc_home_summary()

		self.assertEqual(res2["my_draft_count"], 2)
		self.assertEqual(res2["today_qi_count"], 5)
		self.assertEqual(res2["today_qc_total"], 5 + 20 * 5)
		self.assertEqual(res2["open_task_count"], 0)


if __name__ == "__main__":
	unittest.main()
