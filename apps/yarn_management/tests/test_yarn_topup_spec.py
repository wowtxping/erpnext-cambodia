"""补纱申请：分缸号必须同成分 + 颜色 + 纱支/规格；生产经理签发时对加锁后的库存记录全部复核再扣库存。

Offline: the controller runs against a small fake ``frappe`` (no site needed).
"""

import json
import pathlib
import subprocess
import sys
import types
import unittest

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))

from yarn_management.domain.constants import QC_APPROVED_STATUSES, QC_PASS, TOPUP_WAIT_MANAGER, TOPUP_WAIT_RECEIVE  # noqa: E402
from yarn_management.domain.topup import check_topup_lots, is_same_topup_yarn, spec_key, topup_spec_problem  # noqa: E402
from yarn_management.domain.workflow import yarn_record_belongs_to  # noqa: E402

JS = APP_ROOT / "yarn_management" / "yarn_management" / "doctype" / "yarn_top_up_request" / "yarn_top_up_request.js"


def src(count="2/30", comp="羊毛100%", color="黑"):
	return {"composition_summary": comp, "color_name": color, "yarn_count": count}


def rec(name="YR-L1", count="2/30", comp="羊毛100%", color="黑", stock=10.0, po="PO-1", **kw):
	d = {
		"name": name,
		"composition_summary": comp,
		"color_name": color,
		"yarn_count": count,
		"dye_lot": "DL-" + name,
		"production_order": po,
		"customer": "C1",
		"is_shared": 0,
		"is_stocked": 1,
		"is_closed": 0,
		"qc_status": QC_PASS,
		"current_stock_weight_kg": stock,
		"issued_weight_kg": 0.0,
	}
	d.update(kw)
	return d


def line(lot="YR-L1", kg=2.0, **kw):
	d = {**src(), "yarn_record": "YR-SRC", "source_issue_item": "row-1", "topup_yarn_record": lot, "topup_weight_kg": kg}
	d.update(kw)
	return d


class SpecRuleTests(unittest.TestCase):
	def test_count_must_match(self):
		self.assertFalse(is_same_topup_yarn(src("2/30"), rec(count="2/48")))
		self.assertIn("纱支/规格不一致", topup_spec_problem(src("2/30"), rec(count="2/48")))
		self.assertTrue(is_same_topup_yarn(src("2/30"), rec(count="2/30")))

	def test_composition_and_colour_still_checked(self):
		self.assertIn("成分", topup_spec_problem(src(), rec(comp="棉100%")))
		self.assertIn("颜色", topup_spec_problem(src(), rec(color="白")))

	def test_normalisation_is_cosmetic_only(self):
		self.assertEqual(spec_key(" 2／30 "), "2/30")
		self.assertEqual(spec_key("2/30  NM"), spec_key("2/30 nm"))
		self.assertTrue(is_same_topup_yarn(src("2/30"), rec(count=" 2／30")))
		self.assertNotEqual(spec_key("2/30"), spec_key("2/3"))

	def test_missing_spec_never_matches_by_default(self):
		self.assertIn("人工核对", topup_spec_problem(src(""), rec(count="2/30")))
		self.assertIn("人工核对", topup_spec_problem(src(None), rec(count="")))
		self.assertIn("人工核对", topup_spec_problem(src("2/30"), rec(count="")))

	def _check(self, lines, recs, po="PO-1", customer="C1"):
		return check_topup_lots(lines, {r["name"]: r for r in recs}, po, customer, QC_APPROVED_STATUSES, yarn_record_belongs_to)

	def test_check_lots_ok_and_sums(self):
		need = self._check([line("A", 2), line("A", 3)], [rec("A", stock=5)])
		self.assertEqual(need, {"A": 5.0})

	def test_check_lots_rejects_spec_owner_state_stock(self):
		with self.assertRaisesRegex(ValueError, "纱支/规格不一致"):
			self._check([line("A")], [rec("A", count="2/48")])
		with self.assertRaisesRegex(ValueError, "不属于生产单"):
			self._check([line("A")], [rec("A", po="PO-OTHER")])
		with self.assertRaisesRegex(ValueError, "不可出库"):
			self._check([line("A")], [rec("A", qc_status="不合格")])
		with self.assertRaisesRegex(ValueError, "不可出库"):
			self._check([line("A")], [rec("A", is_closed=1)])
		with self.assertRaisesRegex(ValueError, "库存只有"):
			self._check([line("A", 11)], [rec("A", stock=10)])
		with self.assertRaisesRegex(ValueError, "不存在"):
			self._check([line("GONE")], [])
		# 多款共用 of the same customer is still allowed
		self.assertEqual(self._check([line("A")], [rec("A", po="PO-2", is_shared=1)]), {"A": 2.0})


class JsParityTests(unittest.TestCase):
	"""The dropdown filter (lotsFor) offers exactly what the server accepts."""

	def test_js_lots_filter_matches_server_rule(self):
		code = JS.read_text(encoding="utf-8")
		start = code.index("\tfunction ytuKey(")
		end = code.index("\tfunction ensureLots(")
		fns = code[start:end]
		lots = [rec("A", "2/30"), rec("B", "2/48"), rec("C", " 2／30 "), rec("D", ""), rec("E", "2/30", color="白")]
		rows = [src("2/30"), src("2/48"), src(""), src(" 2/30 NM ")]
		script = fns + "\nconst lots=%s, rows=%s;\nconsole.log(JSON.stringify({keys: %s.map(ytuKey), picks: rows.map(r => lotsFor({__ytu_lots: lots}, r).map(l => l.name))}));" % (
			json.dumps(lots, ensure_ascii=False),
			json.dumps(rows, ensure_ascii=False),
			json.dumps([" 2／30 ", "2/30  NM", "", None, "２/30"], ensure_ascii=False),
		)
		out = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
		self.assertEqual(out["keys"][:4], [spec_key(v) for v in (" 2／30 ", "2/30  NM", "", None)])
		expected = [[l["name"] for l in lots if is_same_topup_yarn(r, l)] for r in rows]
		self.assertEqual(out["picks"], expected)
		self.assertEqual(out["picks"][0], ["A", "C"])
		self.assertEqual(out["picks"][1], ["B"])
		self.assertEqual(out["picks"][2], [])


# --- controller against a fake frappe ---------------------------------------------------------


class _D(dict):
	def __getattr__(self, k):
		try:
			return self[k]
		except KeyError:
			return None

	def __setattr__(self, k, v):
		self[k] = v


class FakeDoc:
	"""Attribute bag like a frappe Document (``items`` must not collide with dict.items)."""

	def __init__(self, store, **kw):
		self.__dict__.update(kw)
		self.__dict__["flags"] = _D()
		self.__dict__["_store"] = store

	def __getattr__(self, k):
		return None

	def as_dict(self):
		return {k: v for k, v in self.__dict__.items() if not k.startswith("_") and k != "flags"}

	def get(self, k, default=None):
		return self.__dict__.get(k, default)

	def set(self, k, v):
		setattr(self, k, v)

	def check_permission(self, *_a):
		return True

	def save(self, **_kw):
		self._store["saved"].append(self.as_dict())


def _fake_frappe(store):
	class Thrown(Exception):
		pass

	fr = types.ModuleType("frappe")
	fr.Thrown = Thrown
	fr.PermissionError = type("PermissionError", (Thrown,), {})
	fr._ = lambda s: s
	fr.whitelist = lambda *a, **k: (lambda fn: fn)

	def throw(msg, exc=None):
		raise (exc or Thrown)(msg)

	fr.throw = throw
	fr.get_roles = lambda *a: ["Manufacturing Manager"]
	fr.session = _D(user="mgr@example.com")
	fr.utils = types.SimpleNamespace(get_fullname=lambda u: "经理", now_datetime=lambda: "2026-12-06 10:00:00")
	fr.has_permission = lambda *a, **k: True

	def get_doc(doctype, name, for_update=False):
		if doctype == "Yarn Record":
			store["locked"].append((name, for_update))
		return store[doctype][name]

	fr.get_doc = get_doc
	fr.db = types.SimpleNamespace(exists=lambda dt, n: n in store.get(dt, {}))

	model = types.ModuleType("frappe.model")
	document = types.ModuleType("frappe.model.document")
	document.Document = object
	fr.model = model
	model.document = document
	return fr, {"frappe": fr, "frappe.model": model, "frappe.model.document": document}


def _load_controller(mods):
	saved = {k: sys.modules.get(k) for k in mods}
	sys.modules.update(mods)
	try:
		for m in [m for m in sys.modules if m.startswith("yarn_management.yarn_management")]:
			sys.modules.pop(m)
		from yarn_management.yarn_management.doctype.yarn_top_up_request import yarn_top_up_request as ctl

		return ctl
	finally:
		for k, v in saved.items():
			if v is None:
				sys.modules.pop(k, None)
			else:
				sys.modules[k] = v
		for m in [m for m in sys.modules if m.startswith("yarn_management.yarn_management")]:
			sys.modules.pop(m)


class ApproveFlowTests(unittest.TestCase):
	def setUp(self):
		self.store = {"saved": [], "locked": [], "Yarn Record": {}, "Yarn Top-up Request": {}}
		self.fr, mods = _fake_frappe(self.store)
		self.ctl = _load_controller(mods)

	def _req(self, lines):
		rows = [FakeDoc(self.store, idx=i, name=f"r{i}", **ln) for i, ln in enumerate(lines, start=1)]
		doc = FakeDoc(self.store, name="YBS-1", topup_status=TOPUP_WAIT_MANAGER, production_order="PO-1", customer="C1", yarn_issue="YI-1", items=rows)
		self.store["Yarn Top-up Request"]["YBS-1"] = doc
		return doc

	def _rec(self, **kw):
		r = FakeDoc(self.store, **rec(**kw))
		self.store["Yarn Record"][r.name] = r
		return r

	def _approve(self):
		return self.ctl.sign_topup_request("YBS-1", "approve", "/files/sig.png")

	def test_same_spec_enough_stock_is_issued(self):
		self._req([line("A", 4)])
		a = self._rec(name="A", stock=10)
		out = self._approve()
		self.assertEqual(out["topup_status"], TOPUP_WAIT_RECEIVE)
		self.assertEqual(a.issued_weight_kg, 4.0)
		self.assertIn(("A", True), self.store["locked"])  # re-read under row lock

	def test_2_30_line_cannot_take_2_48_lot(self):
		doc = self._req([line("B", 4)])
		b = self._rec(name="B", count="2/48")
		with self.assertRaisesRegex(self.fr.Thrown, "纱支/规格不一致"):
			self._approve()
		self.assertEqual(b.issued_weight_kg, 0.0)
		self.assertEqual(doc.topup_status, TOPUP_WAIT_MANAGER)
		self.assertEqual(self.store["saved"], [])

	def test_lot_spec_changed_after_request_blocks_and_nothing_deducted(self):
		# request was saved when both lots were 2/30; then lot B was re-labelled 2/48
		doc = self._req([dict(line("A", 3), source_issue_item="row-1"), dict(line("B", 2), source_issue_item="row-2", yarn_record="YR-SRC2")])
		a = self._rec(name="A")
		b = self._rec(name="B", count="2/48")
		with self.assertRaisesRegex(self.fr.Thrown, "第 2 行.*纱支/规格不一致"):
			self._approve()
		self.assertEqual((a.issued_weight_kg, b.issued_weight_kg), (0.0, 0.0))  # all lines checked before any deduction
		self.assertEqual(doc.topup_status, TOPUP_WAIT_MANAGER)
		self.assertIsNone(doc.manager_signature)
		self.assertEqual(self.store["saved"], [])

	def test_owner_or_state_changed_after_request_blocks(self):
		for change in ({"po": "PO-9"}, {"qc_status": "待检"}, {"is_closed": 1}, {"stock": 1.0}):
			with self.subTest(change=change):
				self.setUp()
				doc = self._req([line("A", 2)])
				a = self._rec(name="A", **change)
				with self.assertRaises(self.fr.Thrown):
					self._approve()
				self.assertEqual(a.issued_weight_kg, 0.0)
				self.assertEqual(doc.topup_status, TOPUP_WAIT_MANAGER)
				self.assertEqual(self.store["saved"], [])

	def test_history_line_without_spec_needs_manual_check(self):
		doc = self._req([line("A", 2, yarn_count="")])
		a = self._rec(name="A")
		with self.assertRaisesRegex(self.fr.Thrown, "人工核对"):
			self._approve()
		self.assertEqual(a.issued_weight_kg, 0.0)
		self.assertEqual(doc.topup_status, TOPUP_WAIT_MANAGER)


if __name__ == "__main__":
	unittest.main()
