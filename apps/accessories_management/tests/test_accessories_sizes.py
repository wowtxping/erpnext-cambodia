from __future__ import annotations

import pathlib
import sys
import unittest

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))

from accessories_management.domain.sizes import (  # noqa: E402
	allocate_by_order_qty,
	allocate_by_weight,
	allocate_evenly,
	category_breakdown_total,
	normalize_category_breakdown,
	normalized_allocations,
	size_total,
	validate_category_breakdown,
)


class TestSizeHelpers(unittest.TestCase):
	def test_size_total_supports_dicts_and_objects(self):
		class Row:
			def __init__(self, qty):
				self.qty = qty

		self.assertEqual(size_total([{"qty": 10}, Row(5), {"qty": None}]), 15)

	def test_allocate_evenly_puts_remainder_first(self):
		self.assertEqual(allocate_evenly(10, 3), [4, 3, 3])
		self.assertEqual(allocate_evenly(0, 2), [0, 0])
		self.assertEqual(allocate_evenly(5, 0), [])

	def test_normalized_allocations_keeps_explicit_total(self):
		rows = [{"qty": 100}, {"qty": 200}]
		self.assertEqual(normalized_allocations(300, rows), [100, 200])

	def test_normalized_allocations_rebalances_when_total_differs(self):
		rows = [{"qty": 0}, {"qty": 0}, {"qty": 0}]
		self.assertEqual(normalized_allocations(10, rows), [4, 3, 3])

	def test_allocate_by_weight_is_proportional_and_sums_to_total(self):
		self.assertEqual(allocate_by_weight(3000, [1200, 800, 1000]), [1200, 800, 1000])
		self.assertEqual(allocate_by_weight(2900, [1200, 800, 1000]), [1160, 773, 967])
		self.assertEqual(sum(allocate_by_weight(7, [1, 1, 1])), 7)
		self.assertEqual(allocate_by_weight(10, [0, 0, 0]), [4, 3, 3])
		self.assertEqual(allocate_by_weight(5, []), [])
		self.assertEqual(allocate_by_weight(100, [0, 50, 50]), [0, 50, 50])

	def test_allocate_by_order_qty_reads_order_qty(self):
		rows = [{"order_qty": 600}, {"order_qty": 300}, {"order_qty": 100}]
		self.assertEqual(allocate_by_order_qty(1000, rows), [600, 300, 100])
		self.assertEqual(allocate_by_order_qty(999, rows), [599, 300, 100])

	def test_normalized_allocations_falls_back_to_order_qty_ratio(self):
		rows = [{"qty": 1, "order_qty": 1200}, {"qty": 1, "order_qty": 800}]
		self.assertEqual(normalized_allocations(1000, rows), [600, 400])

	def test_category_breakdown_normalization_and_validation(self):
		raw = [
			{"po": " PO-2026-01 ", "label": "", "qty": 120},
			{"label": "主唛", "qty": "80"},
			{"po": "PO-2026-02", "label": "洗水唛", "qty": 40},
			{"po": "PO-DRAFT", "label": "", "qty": 0},
			{"po": "", "label": "", "qty": 0},
			{"label": "", "qty": 0},
		]
		cleaned, total = validate_category_breakdown(raw, require_non_empty=True)
		self.assertEqual(
			cleaned,
			[
				{"po": "PO-2026-01", "label": "", "qty": 120},
				{"po": "", "label": "主唛", "qty": 80},
				{"po": "PO-2026-02", "label": "洗水唛", "qty": 40},
				{"po": "PO-DRAFT", "label": "", "qty": 0},
			],
		)
		self.assertEqual(total, 240)
		self.assertEqual(category_breakdown_total(cleaned), 240)
		self.assertEqual(normalize_category_breakdown([{"po": "", "label": "", "qty": 0}]), [])

		with self.assertRaises(ValueError):
			validate_category_breakdown([{"po": "PO-01", "label": "主唛", "qty": -5}])
		with self.assertRaises(ValueError):
			validate_category_breakdown([{"po": "", "label": "", "qty": 50}])
		with self.assertRaises(ValueError):
			validate_category_breakdown([], require_non_empty=True)


if __name__ == "__main__":
	unittest.main()
