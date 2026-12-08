import importlib.util
import pathlib
import sys
import types
import unittest
from unittest.mock import patch

p = pathlib.Path(__file__).resolve().parents[1] / "knitwear_qc" / "desktop_apps.py"
spec = importlib.util.spec_from_file_location("desktop_apps_policy", p)
policy = importlib.util.module_from_spec(spec)
with patch.dict(sys.modules, {"frappe": types.SimpleNamespace()}):
	spec.loader.exec_module(policy)


class DesktopShortcuts(unittest.TestCase):
	def test_nine_unique_symbols(self):
		self.assertEqual(len(policy.APPS), 9)
		self.assertEqual(len({cfg[2] for cfg in policy.APPS.values()}), 9)
		for cfg in policy.APPS.values():
			self.assertTrue((p.parent / "public" / "images" / "desk_apps" / f"{cfg[2]}.svg").is_file())

	def test_no_shortcuts_without_app_install_and_permission(self):
		self.assertEqual(policy.app_shortcuts({}, set(policy.APPS)), [])
		self.assertEqual(policy.app_shortcuts({"page_info": {"qc-forms": {}}}, set()), [])

	def test_permissions_and_alternative_landing(self):
		b = dict(page_info={"qc-forms": {}}, user={"can_read": ["Production Piece Cost"]})
		out = policy.app_shortcuts(b, set(policy.APPS))
		self.assertEqual([(r["app"], r["target"]) for r in out], [
			("knitwear_qc", "qc-forms"), ("knitwear_piece_rate", "Production Piece Cost"),
		])
		self.assertNotIn("worker_grievance", [r["app"] for r in out])
