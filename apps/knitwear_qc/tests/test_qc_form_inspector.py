"""验货QC 筛选：列表显示、筛选选项和筛选查询同一套人员规则（审计 v1.3.69 第 3 项）。

An in-memory get_list evaluates the real filters, so option counts can be compared with
the list's totals for the same dates / permissions.
"""

from __future__ import annotations

import pathlib
import sys
import types
import unittest
from unittest import mock

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))

from test_qc_form_list import Doc, _stub, aggregating, mod  # noqa: E402

QI = "Quality Inspection"
KNIT = "QC Knitting Patrol Report"

USERS = {
	"sokha@x": ("Sokha", 1),
	"old.qc@x": ("Dara", 0),  # 停用账号
	"dara2@x": ("Dara", 1),  # 同名账号
	"clerk@x": ("Clerk", 1),
}


def _match(doc, f):
	_dt, field, op, val = f
	have = doc.get(field)
	if op == "=":
		return str(have or "") == str(val)
	if op == "<":
		return int(have or 0) < int(val)
	if op == ">=":
		return str(have) >= str(val)
	if op == "<=":
		return str(have) <= str(val)
	if op == "in":
		return have in val
	if op == "is":
		return bool(have) if val == "set" else not have
	raise AssertionError(op)


def _db(rows):
	"""rows: {doctype: [Doc]} → fake get_list honouring filters (stage + others)."""

	def get_list(doctype, fields=None, filters=None, or_filters=None, pluck=None, **kw):
		out = [d for d in rows.get(doctype, []) if all(_match(d, f) for f in filters or [])]
		return [d.name for d in out] if pluck else out

	return aggregating(get_list)


def _doc(name, **kw):
	base = {"name": name, "docstatus": 1, "report_date": "2026-12-03", "modified": name, "customer": "", "customer_style": ""}
	base.update(kw)
	return Doc(**base)


class InspectorRuleTests(unittest.TestCase):
	def setUp(self):
		self.rows = {
			QI: [
				# 旧质检单：没填查货QC → 按创建人
				_doc("QI-OLD", inspection_stage="首件 Initial", qc_inspector="", owner="sokha@x", report_status="接受"),
				_doc("QI-NEW", inspection_stage="首件 Initial", qc_inspector="Sokha", owner="clerk@x", report_status="接受"),
				_doc("QI-DARA", inspection_stage="中期 In-line", qc_inspector="Dara", owner="clerk@x", report_status="接受"),
			],
			KNIT: [
				# 停用 QC 签过的报告
				_doc("WJ-1", qc_signed_by="old.qc@x", owner="clerk@x", verdict="接受 Accept"),
				# 有签名人：不按创建人 clerk 筛出
				_doc("WJ-2", qc_signed_by="dara2@x", owner="clerk@x", verdict="接受 Accept"),
				# 没签名人 → 创建人
				_doc("WJ-3", qc_signed_by=None, owner="clerk@x", verdict="接受 Accept"),
				_doc("WJ-DRAFT-CANCELLED", docstatus=2, qc_signed_by="sokha@x", owner="sokha@x", verdict="接受 Accept"),
			],
		}
		self.fake, _ = _stub()
		self.fake.get_list = mock.Mock(side_effect=_db(self.rows))
		self.fake.db.get_value.side_effect = lambda dt, name, field: USERS.get(name, (None,))[0]
		# the old code looked users up with enabled=1; the new rule never needs that
		self.fake.get_all = mock.Mock(side_effect=lambda *a, **k: [Doc(name=n, full_name=v[0]) for n, v in USERS.items() if v[1]])
		self.api_stub = types.ModuleType("knitwear_qc.api")
		self.api_stub.WORK_GROUP_ROWS = (("A",),)

	def _list(self, inspector=None, **kw):
		with mock.patch.object(self.fake, "has_permission", self.fake.has_permission), mock.patch.object(mod, "frappe", self.fake):
			return mod.get_qc_form_list(group="qa", inspector=inspector, page_length=100, **kw)

	def _options(self, **kw):
		with mock.patch.object(mod, "frappe", self.fake), mock.patch.dict(sys.modules, {"knitwear_qc.api": self.api_stub}):
			return mod.get_qc_form_filter_options(group="qa", **kw)["inspectors"]

	def _names(self, inspector):
		return sorted(r["name"] for r in self._list(inspector)["rows"])

	def test_old_qi_without_qc_found_by_creator(self):
		self.assertEqual(self._names("user:sokha@x"), ["QI-OLD"])
		self.assertEqual(self._names("name:Sokha"), ["QI-NEW"])  # 姓名原值匹配，不并到同名账号

	def test_report_signed_by_disabled_qc_found(self):
		self.assertEqual(self._names("user:old.qc@x"), ["WJ-1"])

	def test_signed_report_not_matched_by_creator(self):
		self.assertEqual(self._names("user:clerk@x"), ["WJ-3"])

	def test_same_name_accounts_are_separate(self):
		self.assertEqual(self._names("user:dara2@x"), ["WJ-2"])
		self.assertEqual(self._names("user:old.qc@x"), ["WJ-1"])
		self.assertEqual(self._names("name:Dara"), ["QI-DARA"])
		labels = {o["value"]: o["label"] for o in self._options()}
		self.assertEqual(labels["user:old.qc@x"], "Dara · old.qc@x")
		self.assertEqual(labels["user:dara2@x"], "Dara · dara2@x")
		self.assertEqual(labels["name:Dara"], "Dara")
		self.assertEqual(len(set(labels.values())), len(labels))

	def test_option_counts_equal_filtered_totals(self):
		opts = self._options()
		self.assertEqual(
			{o["value"] for o in opts},
			{"user:sokha@x", "name:Sokha", "name:Dara", "user:old.qc@x", "user:dara2@x", "user:clerk@x"},
		)
		for o in opts:
			with self.subTest(option=o["value"]):
				self.assertEqual(self._list(o["value"])["total"], o["n"])
		# every listed row's key is offered, and rows show the option's person
		for r in self._list()["rows"]:
			self.assertIn(r["inspector_key"], {o["value"] for o in opts})
		self.assertEqual(sum(o["n"] for o in opts), self._list()["total"])

	def test_option_counts_follow_dates_and_permissions(self):
		self.rows[KNIT].append(_doc("WJ-OLD", report_date="2026-10-01", qc_signed_by="old.qc@x", owner="x", verdict="接受 Accept"))
		kw = {"period": "custom", "from_date": "2026-12-01", "to_date": "2026-12-05"}
		n = {o["value"]: o["n"] for o in self._options(**kw)}["user:old.qc@x"]
		self.assertEqual(n, 1)
		self.assertEqual(self._list("user:old.qc@x", **kw)["total"], 1)
		self.assertEqual(self._list("user:old.qc@x")["total"], 2)
		# no read permission on the reports → neither options nor list show them
		self.fake.has_permission = mock.Mock(side_effect=lambda dt, *a, **k: dt != KNIT)
		self.assertNotIn("user:old.qc@x", {o["value"] for o in self._options()})
		self.assertEqual(self._list("user:old.qc@x")["total"], 0)

	def test_combines_with_other_filters(self):
		self.assertEqual(self._list("user:clerk@x", verdict="不接受")["total"], 0)
		self.assertEqual(self._list("user:clerk@x", verdict="接受")["total"], 1)
		self.assertEqual(self._list("user:sokha@x", types='["initial"]')["total"], 1)


class PageJsTests(unittest.TestCase):
	def test_page_sends_key_and_shows_label(self):
		js = (APP_ROOT / "knitwear_qc" / "qc_dashboards" / "page" / "qc_forms" / "qc_forms.js").read_text(encoding="utf-8")
		self.assertIn("var value = r.value || r.label;", js)
		self.assertIn("me.state.inspector_label = titles[v]", js)
		self.assertIn("inspector: s.inspector,", js)


if __name__ == "__main__":
	unittest.main()
