"""Regression tests for the 2026-12-02 dev review fixes."""

import unittest

from knitwear_piece_rate.domain.pricing import (
	LINKING_RATE_UOM,
	STATE_APPROVED,
	DomainValidationError,
	compute_estimated_fee,
	normalize_approval_work_groups,
	pieces_per_rate_unit,
	select_effective_rate,
)

BASE = dict(
	docstatus=1, workflow_state=STATE_APPROVED, factory="F", customer="C",
	style_no="S1", stage_process="织机", work_mode="A", supplier=None,
)


def _pick(candidates):
	return select_effective_rate(
		candidates, factory="F", customer="C", style_no="S1", process="织机",
		work_mode="A", supplier="", pricing_date="2026-12-01",
	)


class ZeroPriceRateTests(unittest.TestCase):
	def test_unpriced_newer_version_does_not_shadow_priced_one(self):
		rows = [
			dict(BASE, name="v1", unit_price=0.5, effective_date="2026-11-01", version_no=1),
			dict(BASE, name="v2", unit_price=0, effective_date="2026-11-30", version_no=2),
		]
		self.assertEqual(_pick(rows)["name"], "v1")

	def test_only_unpriced_versions_means_no_rate(self):
		rows = [dict(BASE, name="v1", unit_price=None, effective_date="2026-11-01", version_no=1)]
		self.assertIsNone(_pick(rows))


class DozenFeeTests(unittest.TestCase):
	def test_dozen_rate_is_divided_by_twelve(self):
		self.assertEqual(pieces_per_rate_unit(LINKING_RATE_UOM), 12)
		# 120 pieces at $6.00 per dozen = 10 dozen = $60.00
		self.assertEqual(compute_estimated_fee(120, 6, LINKING_RATE_UOM), 60.0)

	def test_piece_rate_unchanged(self):
		self.assertEqual(compute_estimated_fee(120, 0.5, "件"), 60.0)
		self.assertEqual(compute_estimated_fee(120, 0.5), 60.0)


class ProcessGroupTests(unittest.TestCase):
	def test_group_outside_process_is_rejected(self):
		with self.assertRaises(DomainValidationError):
			normalize_approval_work_groups("A,C", "织机")

	def test_groups_inside_process_pass(self):
		self.assertEqual(normalize_approval_work_groups("XY,A", "织机"), "A,XY")
		self.assertEqual(normalize_approval_work_groups("C,YX", "缝盘"), "C,YX")

	def test_without_process_any_known_group_passes(self):
		self.assertEqual(normalize_approval_work_groups("C,XY"), "C,XY")


if __name__ == "__main__":
	unittest.main()
