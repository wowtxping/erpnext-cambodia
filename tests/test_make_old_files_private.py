"""Patch that turns old public signatures/photos into private files: URL matching rules.

The disk/DB side was verified on a local site (repeat runs, shared File records, letter-head
files left alone, missing files, name collisions).
"""

import importlib.util
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "apps/knitwear_qc/knitwear_qc/patches/make_old_files_private.py"
PATCHES_TXT = ROOT / "apps/knitwear_qc/knitwear_qc/patches.txt"


def load_patch():
	frappe = types.ModuleType("frappe")
	utils = types.ModuleType("frappe.utils")
	utils.get_files_path = lambda *a, **k: "/nonexistent"
	frappe.utils = utils
	saved = {k: sys.modules.get(k) for k in ("frappe", "frappe.utils")}
	sys.modules.update({"frappe": frappe, "frappe.utils": utils})
	try:
		spec = importlib.util.spec_from_file_location("make_old_files_private", PATCH)
		module = importlib.util.module_from_spec(spec)
		spec.loader.exec_module(module)
		return module
	finally:
		for k, v in saved.items():
			if v is None:
				sys.modules.pop(k, None)
			else:
				sys.modules[k] = v


class PublicUrlTest(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		cls.m = load_patch()

	def test_plain_attach_value_keeps_spaces(self):
		self.assertEqual(self.m.public_urls("/files/pc 1.jpg"), ["/files/pc 1.jpg"])
		self.assertEqual(self.m.public_urls("/files/a.png?fid=1"), ["/files/a.png"])

	def test_private_urls_are_not_public(self):
		self.assertEqual(self.m.public_urls("/private/files/a.png"), [])
		self.assertEqual(self.m.public_urls("see /private/files/a.png and /files/b.png."), ["/files/b.png"])

	def test_json_and_html(self):
		self.assertEqual(
			self.m.public_urls('["/files/a.jpg", "/private/files/b.jpg", "/files/c.jpg"]'),
			["/files/a.jpg", "/files/c.jpg"],
		)
		self.assertEqual(self.m.public_urls('<img src="/files/x.png">'), ["/files/x.png"])

	def test_non_strings(self):
		self.assertEqual(self.m.public_urls(None), [])
		self.assertEqual(self.m.public_urls(3), [])

	def test_registered_post_model_sync(self):
		text = PATCHES_TXT.read_text()
		self.assertIn("knitwear_qc.patches.make_old_files_private", text.split("[post_model_sync]", 1)[1])


if __name__ == "__main__":
	unittest.main()
