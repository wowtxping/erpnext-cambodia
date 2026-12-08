import pathlib
import sys
import unittest

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))

from yarn_management.domain.standards import (  # noqa: E402
	compute_blend_standards,
	default_fiber_standards_map,
	evaluate_gray_scale,
	evaluate_moisture,
	evaluate_shrinkage,
	evaluate_yarn_count,
	regain_to_moisture_content,
)


class TestYarnStandards(unittest.TestCase):
	def test_regain_and_moisture_content_conversion(self):
		# Cashmere/Wool official regain 15.0% -> moisture content 15/115*100 = 13.04%
		self.assertEqual(regain_to_moisture_content(15.0), 13.04)
		# Cotton 8.5% -> 8.5/108.5*100 = 7.83%
		self.assertEqual(regain_to_moisture_content(8.5), 7.83)
		self.assertEqual(regain_to_moisture_content(0.0), 0.0)

	def test_blend_weighted_calculation(self):
		std_map = default_fiber_standards_map()
		# 50% Cotton (8.5%) + 50% Polyester (0.4%) => 4.45% weighted regain
		res = compute_blend_standards(
			[{"fiber": "棉", "percentage": 50}, {"fiber": "涤纶", "percentage": 50}],
			std_map,
		)
		self.assertEqual(res["composition_text"], "50% 棉 + 50% 涤纶")
		self.assertEqual(res["standard_regain_pct"], 4.45)
		self.assertEqual(res["standard_moisture_pct"], regain_to_moisture_content(4.45))
		self.assertEqual(res["shrinkage_len_min"], -3.25)
		self.assertEqual(res["shrinkage_len_max"], 2.0)

		with self.assertRaises(ValueError):
			compute_blend_standards([{"fiber": "棉", "percentage": 60}], std_map)

	def test_lab_evaluations(self):
		self.assertEqual(evaluate_yarn_count(26.0, 26.5, 3.5)["result"], "PASS")
		self.assertEqual(evaluate_yarn_count(26.0, 28.0, 3.5)["result"], "FAIL")

		self.assertEqual(evaluate_gray_scale("4-5", "4"), "PASS")
		self.assertEqual(evaluate_gray_scale("4", "4"), "PASS")
		self.assertEqual(evaluate_gray_scale("3-4", "4"), "FAIL")

		shr_ok = evaluate_shrinkage(50.0, 48.5, 40.0, 39.2, -5.0, 3.0, -5.0, 3.0)
		self.assertEqual(shr_ok["length_shrinkage_pct"], -3.0)
		self.assertEqual(shr_ok["width_shrinkage_pct"], -2.0)
		self.assertEqual(shr_ok["result"], "PASS")

		shr_fail = evaluate_shrinkage(50.0, 45.0, 40.0, 39.2, -5.0, 3.0, -5.0, 3.0)
		self.assertEqual(shr_fail["result"], "FAIL")

		m_ok = evaluate_moisture(13.5, 13.04, 15.0, 1.5, mode="含水率 %")
		self.assertEqual(m_ok["result"], "PASS")
		m_fail = evaluate_moisture(16.0, 13.04, 15.0, 1.5, mode="含水率 %")
		self.assertEqual(m_fail["result"], "FAIL")
		r_ok = evaluate_moisture(15.2, 13.04, 15.0, 1.5, mode="回潮率 %")
		self.assertEqual(r_ok["result"], "PASS")

	def test_wash_shrinkage_requires_both_dimensions(self):
		self.assertEqual(evaluate_shrinkage(50.0, 49.0, None, None)["result"], "")
		self.assertEqual(evaluate_shrinkage(50.0, 49.0, 40.0, -39.0)["result"], "")


if __name__ == "__main__":
	unittest.main()
