"""同部门多行提交：部门合计、仅最后一行对比欠数、发织数/发缝数。"""

import importlib
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
TESTS_DIR = pathlib.Path(__file__).resolve().parent
for p in (APP_ROOT, TESTS_DIR):
	if str(p) not in sys.path:
		sys.path.insert(0, str(p))

from completion.domain.workflow import (  # noqa: E402
	DEPARTMENTS,
	department_total,
	STAGE_MULTI,
	apply_manager_return,
	normalize_issued_qty,
	validate_department_finish,
	validate_extra_entry,
	validate_stage_submission,
)

_order_tests = importlib.import_module("test_completion_order")
_FakeDocument = _order_tests._FakeDocument
_load_controller = _order_tests._load_controller


class TestDomainMultiRows(unittest.TestCase):
	def test_department_total(self):
		self.assertIsNone(department_total(None, []))
		self.assertEqual(department_total(600, []), 600)
		self.assertEqual(department_total(600, [300, 100]), 1000)
		self.assertEqual(department_total(None, [300]), 300)

	def test_issued_qty_only_for_knitting_and_linking(self):
		self.assertEqual(normalize_issued_qty("织机", "1200"), 1200)
		self.assertEqual(normalize_issued_qty("缝挑", 900), 900)
		self.assertIsNone(normalize_issued_qty("织机", ""))
		self.assertIsNone(normalize_issued_qty("查片", 500))
		with self.assertRaisesRegex(ValueError, "发织数"):
			normalize_issued_qty("织机", -1)
		with self.assertRaisesRegex(ValueError, "发缝数"):
			normalize_issued_qty("缝挑", 1.5)

	def test_stage_submission_keeps_issued_qty_and_uses_extra_total(self):
		res = validate_stage_submission(
			{"signature_url": "/files/s.jpg", "work_group": "A", "completion_date": "2026-12-05",
			 "completed_qty": 400, "issued_qty": "1000", "extra_total": 600},
			1000, None, "织机",
		)
		self.assertEqual(res["issued_qty"], 1000)
		self.assertEqual(res["completed_qty"], 400)
		self.assertEqual(res["order_variance"], 0)

	def test_extra_entry_reason_only_on_last_row(self):
		prev = {"department": "织机", "completed_qty": 1000}
		base = {"signature_url": "/files/s.jpg", "work_group": "A", "completion_date": "2026-12-05", "completed_qty": 300}
		# not the last row: short but no reason needed
		res = validate_extra_entry(base, "查片", 1000, 600, prev)
		self.assertEqual(res["new_total"], 900)
		with self.assertRaisesRegex(ValueError, "少于前道"):
			validate_extra_entry(base, "查片", 1000, 600, prev, is_last=True)
		res = validate_extra_entry({**base, "completed_qty": 400, "issued_qty": 50}, "查片", 1000, 600, prev, is_last=True)
		self.assertEqual(res["prev_variance"], 0)
		self.assertIsNone(res["issued_qty"])  # 查片 has no 发织/发缝数

	def test_multi_row_first_submission_skips_reason_and_stays_open(self):
		res = validate_stage_submission(
			{"signature_url": "/files/s.jpg", "work_group": "A", "completion_date": "2026-12-05",
			 "completed_qty": 600, "multi_row": 1},
			1000, None, "织机",
		)
		self.assertEqual(res["stage_status"], STAGE_MULTI)
		self.assertEqual(res["multi_row"], 1)
		with self.assertRaisesRegex(ValueError, "少产"):
			validate_department_finish(900, 1000, None, "")
		self.assertEqual(validate_department_finish(900, 1000, None, "分批")["order_variance"], -100)

	def test_extra_entry_requires_signature_group_and_positive_qty(self):
		base = {"signature_url": "/files/s.jpg", "work_group": "A", "completion_date": "2026-12-05", "completed_qty": 10}
		for bad, msg in (({"signature_url": ""}, "签名"), ({"work_group": "ZZ"}, "组别"), ({"completed_qty": 0}, "大于 0")):
			with self.assertRaisesRegex(ValueError, msg):
				validate_extra_entry({**base, **bad}, "织机", 10, 0, None)


def _stage(dept, order, status, qty=None, **kw):
	row = dict(
		name=f"row-{order}", department=dept, department_order=order, stage_status=status, is_skipped=0,
		work_group="A", completion_date="2026-12-01", completed_qty=qty, shipped_qty=None, stock_qty=None,
		issued_qty=None, variance_reason="", supervisor_signature="/files/s.jpg" if status == "已完工" else "",
	)
	row.update(kw)
	return _FakeDocument(**row)


class TestControllerMultiRows(unittest.TestCase):
	def setUp(self):
		self._tmp = tempfile.TemporaryDirectory()
		self.addCleanup(self._tmp.cleanup)
		self.mod, self.frappe = _load_controller(pathlib.Path(self._tmp.name))

	def _order(self, stages, entries=None, **kw):
		doc = self.mod.CompletionOrder(
			name="CO-1", order_qty=1000, approved_on=None, manager_signature="", overall_status="进行中",
			stages=stages, extra_entries=entries or [], **kw,
		)
		doc.validate = lambda: doc._recalculate_rows_and_summary()
		return doc

	def _full_stages(self, knit_status="已完工"):
		statuses = [knit_status, "已完工", "未完工"] + ["待前序"] * 5
		qtys = [600, 600, None] + [None] * 5
		return [_stage(d, i + 1, statuses[i], qtys[i]) for i, d in enumerate(DEPARTMENTS)]

	def _multi_stages(self):
		"""织机 in 多行中 with row 1 = 600; later departments not started."""
		statuses = ["多行中", "未完工"] + ["待前序"] * 6
		stages = [_stage(d, i + 1, statuses[i], 600 if i == 0 else None) for i, d in enumerate(DEPARTMENTS)]
		stages[0].multi_row = 1
		return stages

	def test_recalculate_sums_rows_and_moves_comparison_to_last_row(self):
		stages = self._full_stages()
		stages[0].issued_qty = 1100
		entries = [
			_FakeDocument(department="织机", entry_no=3, completed_qty=100, issued_qty=None),
			_FakeDocument(department="织机", entry_no=2, completed_qty=300, issued_qty=50),
		]
		doc = self._order(stages, entries)
		doc._recalculate_rows_and_summary()

		knit, check = doc.stages[0], doc.stages[1]
		self.assertEqual(knit.total_completed_qty, 1000)
		self.assertEqual(knit.total_issued_qty, 1150)
		self.assertEqual(knit.entry_count, 3)
		self.assertEqual(knit.order_variance, 0)
		row2 = next(e for e in entries if e.entry_no == 2)
		row3 = next(e for e in entries if e.entry_no == 3)
		self.assertIsNone(row2.order_variance)
		self.assertEqual(row3.order_variance, 0)
		self.assertEqual(check.prev_completed_qty, 1000)
		self.assertEqual(check.prev_variance, -400)

	def test_issued_qty_cleared_for_other_departments(self):
		stages = self._full_stages()
		stages[1].issued_qty = 99
		doc = self._order(stages)
		doc._recalculate_rows_and_summary()
		self.assertIsNone(doc.stages[1].issued_qty)

	def test_complete_stage_with_multi_row_keeps_next_department_waiting(self):
		stages = [_stage(d, i + 1, "草稿" if i == 0 else "待前序") for i, d in enumerate(DEPARTMENTS)]
		doc = self._order(stages, current_department="织机")
		self.frappe.get_roles = lambda *a, **k: ["Completion Knitting Supervisor"]
		self.frappe.get_doc = Mock(return_value=doc)
		with patch.object(self.mod, "frappe", self.frappe):
			self.mod.complete_stage("CO-1", "织机", "/files/s.jpg", "A", "2026-12-03", 600, multi_row=1)
		self.assertEqual(doc.stages[0].stage_status, "多行中")
		self.assertEqual(doc.stages[1].stage_status, "待前序")
		self.assertEqual(doc.current_department, "织机")
		self.assertEqual(doc.progress_label, "织机-多行中")

	def test_add_rows_then_last_row_finishes_department(self):
		doc = self._order(self._multi_stages())
		self.frappe.get_roles = lambda *a, **k: ["Completion Knitting Supervisor"]
		self.frappe.get_doc = Mock(return_value=doc)
		with patch.object(self.mod, "frappe", self.frappe):
			self.mod.add_department_entry("CO-1", "织机", "/files/s2.jpg", work_group="S", completion_date="2026-12-04",
			                              completed_qty=300, issued_qty=320)
			self.assertEqual(doc.stages[0].stage_status, "多行中")
			self.assertEqual(doc.stages[1].stage_status, "未完工")  # untouched, not promoted further
			self.assertEqual(doc.current_department, "织机")
			with self.assertRaisesRegex(ValueError, "少产"):
				self.mod.add_department_entry("CO-1", "织机", "/files/s3.jpg", "C", "2026-12-05", 50, is_last=1)
			self.mod.add_department_entry("CO-1", "织机", "/files/s3.jpg", "C", "2026-12-05", 100, is_last=1)
		self.assertEqual([e.entry_no for e in doc.extra_entries], [2, 3])
		self.assertEqual(doc.extra_entries[0].issued_qty, 320)
		self.assertEqual(doc.stages[0].stage_status, "已完工")
		self.assertEqual(doc.stages[0].total_completed_qty, 1000)
		self.assertIsNone(doc.extra_entries[0].order_variance)
		self.assertEqual(doc.extra_entries[1].order_variance, 0)

	def test_finish_department_requires_reason_when_short(self):
		doc = self._order(self._multi_stages(), [_FakeDocument(department="织机", entry_no=2, completed_qty=300)])
		doc.stages[1].stage_status = "待前序"
		self.frappe.get_roles = lambda *a, **k: ["Completion Knitting Supervisor"]
		self.frappe.get_doc = Mock(return_value=doc)
		with patch.object(self.mod, "frappe", self.frappe):
			with self.assertRaisesRegex(ValueError, "少产"):
				self.mod.finish_department("CO-1", "织机")
			self.mod.finish_department("CO-1", "织机", "余 100 件报废")
		self.assertEqual(doc.stages[0].stage_status, "已完工")
		self.assertEqual(doc.stages[1].stage_status, "未完工")
		self.assertEqual(doc.extra_entries[0].variance_reason, "余 100 件报废")
		self.assertEqual(doc.extra_entries[0].order_variance, -100)

	def test_add_department_entry_guards(self):
		self.frappe.get_doc = Mock()
		with patch.object(self.mod, "frappe", self.frappe):
			self.frappe.get_doc.return_value = self._order(self._multi_stages())
			self.frappe.get_roles = lambda *a, **k: ["Completion Linking Supervisor"]
			with self.assertRaises(PermissionError):
				self.mod.add_department_entry("CO-1", "织机", "/files/s.jpg", "A", "2026-12-05", 10)
			# department signed normally (multi-row not ticked)
			self.frappe.get_doc.return_value = self._order(self._full_stages())
			self.frappe.get_roles = lambda *a, **k: ["Completion Knitting Supervisor"]
			with self.assertRaisesRegex(ValueError, "未勾选"):
				self.mod.add_department_entry("CO-1", "织机", "/files/s.jpg", "A", "2026-12-05", 10)
			# approved order
			approved = self._order(self._multi_stages())
			approved.overall_status = "已完成"
			self.frappe.get_doc.return_value = approved
			with self.assertRaisesRegex(ValueError, "已审批完成"):
				self.mod.add_department_entry("CO-1", "织机", "/files/s.jpg", "A", "2026-12-05", 400)

	def test_returned_department_can_resign_with_multi_rows(self):
		stages = self._full_stages(knit_status="已退回")
		doc = self._order(stages, current_department="织机")
		self.frappe.get_roles = lambda *a, **k: ["Completion Knitting Supervisor"]
		self.frappe.get_doc = Mock(return_value=doc)
		with patch.object(self.mod, "frappe", self.frappe):
			self.mod.complete_stage("CO-1", "织机", "/files/s.jpg", "A", "2026-12-03", 500, multi_row=1)
			self.assertEqual(doc.stages[0].stage_status, "多行中")
			self.assertIsNone(doc.stages[1].prev_variance)  # 查片 frozen (unchanged) until 织机 is finished
			self.mod.add_department_entry("CO-1", "织机", "/files/s2.jpg", "S", "2026-12-04", 500, is_last=1)
		self.assertEqual(doc.stages[0].stage_status, "已完工")
		self.assertEqual(doc.stages[1].stage_status, "已完工")
		self.assertEqual(doc.stages[1].prev_completed_qty, 1000)
		self.assertEqual(doc.stages[1].prev_variance, -400)

	def test_return_blocked_while_department_in_multi_rows(self):
		stages = [s.as_dict() for s in self._multi_stages()]
		with self.assertRaisesRegex(ValueError, "多行提交"):
			apply_manager_return(stages, "织机")

	def test_direct_save_cannot_touch_extra_entries(self):
		prev = self._order(self._full_stages(), [_FakeDocument(name="e1", department="织机", entry_no=2, completed_qty=300)],
		                   current_department="缝挑")
		curr = self._order(self._full_stages(), [_FakeDocument(name="e1", department="织机", entry_no=2, completed_qty=900)],
		                   current_department="缝挑")
		with self.assertRaises(PermissionError):
			curr._guard_direct_save(prev, ["Completion Knitting Supervisor"], is_admin=False)
		curr._guard_direct_save(prev, ["System Manager"], is_admin=True)


if __name__ == "__main__":
	unittest.main()
