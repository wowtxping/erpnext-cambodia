"""Offline checks for the desk/PWA auto-refresh (client_version.py + version_guard.js)."""

from __future__ import annotations

import importlib
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
import unittest.mock

QC_ROOT = Path(__file__).resolve().parents[1]
GUARD_JS = QC_ROOT / "knitwear_qc" / "public" / "js" / "version_guard.js"


def load_module(app_paths, hooks, sites_path, client_scripts=(3, "2026-12-06 10:00:00")):
	frappe = types.ModuleType("frappe")
	frappe.whitelist = lambda **kw: (lambda f: f)
	frappe.get_installed_apps = lambda: list(app_paths)
	frappe.get_app_path = lambda app: app_paths[app]
	frappe.get_hooks = lambda key: hooks.get(key, [])
	frappe.conf = {}
	frappe.local = types.SimpleNamespace(sites_path=sites_path, response={})
	frappe.db = types.SimpleNamespace(sql=lambda q: [client_scripts])
	sys.modules["frappe"] = frappe
	sys.path.insert(0, str(QC_ROOT))
	try:
		sys.modules.pop("knitwear_qc.client_version", None)
		mod = importlib.import_module("knitwear_qc.client_version")
	finally:
		sys.path.pop(0)
	return mod, frappe


class ClientVersionTests(unittest.TestCase):
	def setUp(self):
		self.tmp = tempfile.TemporaryDirectory()
		root = Path(self.tmp.name)
		self.app = root / "myapp" / "myapp"
		(self.app / "mod" / "doctype" / "thing").mkdir(parents=True)
		(self.app / "mod" / "page" / "home").mkdir(parents=True)
		(self.app / "mod" / "doctype" / "thing" / "thing.js").write_text("a")
		(self.app / "mod" / "page" / "home" / "home.js").write_text("b")
		(self.app / "mod" / "doctype" / "thing" / "thing.py").write_text("x")
		self.sites = root / "sites"
		(self.sites / "assets").mkdir(parents=True)
		(self.sites / "assets" / "assets.json").write_text("{}")
		self.hooks = {"app_include_js": ["/assets/myapp/js/a.js?h=111"], "app_include_css": []}

	def tearDown(self):
		self.tmp.cleanup()
		sys.modules.pop("frappe", None)

	def version(self, **kw):
		mod, _ = load_module({"myapp": str(self.app)}, self.hooks, str(self.sites), **kw)
		return mod.get_client_version()["version"]

	def test_stable_when_nothing_changes(self):
		self.assertEqual(self.version(), self.version())

	def test_changes_with_form_script(self):
		before = self.version()
		(self.app / "mod" / "doctype" / "thing" / "thing.js").write_text("a2")
		self.assertNotEqual(before, self.version())

	def test_changes_with_page_script(self):
		before = self.version()
		(self.app / "mod" / "page" / "home" / "home.js").write_text("b2")
		self.assertNotEqual(before, self.version())

	def test_python_changes_do_not_force_reload(self):
		before = self.version()
		(self.app / "mod" / "doctype" / "thing" / "thing.py").write_text("y")
		self.assertEqual(before, self.version())

	def test_changes_with_include_hash(self):
		before = self.version()
		self.hooks["app_include_js"] = ["/assets/myapp/js/a.js?h=222"]
		self.assertNotEqual(before, self.version())

	def test_changes_with_asset_build_and_client_scripts(self):
		before = self.version()
		os.utime(self.sites / "assets" / "assets.json", (1, 1))
		after_build = self.version()
		self.assertNotEqual(before, after_build)
		self.assertNotEqual(after_build, self.version(client_scripts=(4, "2026-12-07 08:00:00")))

	def test_missing_assets_json_is_stable_not_random(self):
		(self.sites / "assets" / "assets.json").unlink()
		self.assertEqual(self.version(), self.version())

	def test_boot_carries_the_version_the_page_is_rendered_with(self):
		mod, _ = load_module({"myapp": str(self.app)}, self.hooks, str(self.sites))
		boot = {}
		mod.extend_bootinfo(bootinfo=boot)
		self.assertEqual(boot["ss_client_version"], mod.get_client_version()["version"])

	def test_boot_never_breaks_on_error(self):
		mod, _ = load_module({"myapp": str(self.app)}, self.hooks, str(self.sites))
		boot = {}
		with unittest.mock.patch.object(mod, "compute_client_version", side_effect=RuntimeError("x")):
			mod.extend_bootinfo(boot)
		self.assertEqual(boot["ss_client_version"], "")

	def test_code_hash_cached_per_process(self):
		mod, _ = load_module({"myapp": str(self.app)}, self.hooks, str(self.sites))
		first = mod.get_client_version()["version"]
		(self.app / "mod" / "page" / "home" / "home.js").write_text("changed without restart")
		self.assertEqual(first, mod.get_client_version()["version"])


class VersionGuardTests(unittest.TestCase):
	def test_hooks_loads_guard_on_every_desk_page(self):
		hooks = (QC_ROOT / "knitwear_qc" / "hooks.py").read_text(encoding="utf-8")
		self.assertIn('"/assets/knitwear_qc/js/version_guard.js",', hooks)
		self.assertIn("app_include_js = _stamp_assets(app_include_js)", hooks)
		# extend_bootinfo (runs on every desk load), not boot_session (cached with the session)
		# 列表里可以有别的 hook（如 desktop_apps），只要包含 client_version 的那条
		block = re.search(r"^extend_bootinfo = \[(.*?)\]", hooks, re.S | re.M)
		self.assertIsNotNone(block)
		self.assertIn('"knitwear_qc.client_version.extend_bootinfo"', block.group(1))
		self.assertNotIn("boot_session", hooks)

	def test_guard_has_no_foreground_polling_or_shared_seen_flag(self):
		js = GUARD_JS.read_text(encoding="utf-8")
		self.assertIn("frappe.boot.ss_client_version", js)
		self.assertNotIn("MIN_GAP_MS", js)
		self.assertNotIn('check("poll")', js)
		self.assertNotIn('STORE_KEY', js)

	def test_guard_calls_whitelisted_method(self):
		js = GUARD_JS.read_text(encoding="utf-8")
		self.assertIn("knitwear_qc.client_version.get_client_version", js)
		src = (QC_ROOT / "knitwear_qc" / "client_version.py").read_text(encoding="utf-8")
		self.assertIn("def get_client_version", src)
		self.assertIn("@frappe.whitelist(", src)
		self.assertNotIn(".register(", js)

	def test_behaviour_in_fake_browser(self):
		node = shutil.which("node") or shutil.which("node.exe")
		if not node:
			self.skipTest("node not installed")
		result = subprocess.run(
			[node, str(Path(__file__).with_name("version_guard_node.cjs")), str(GUARD_JS)],
			capture_output=True,
			text=True,
			timeout=60,
		)
		self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
	unittest.main()
