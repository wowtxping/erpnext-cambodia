import importlib.util
import pathlib
import sys
import types
import unittest


APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
REMEMBER_ME_PATH = APP_ROOT / "knitwear_qc" / "remember_me.py"
INSTALL_PATH = APP_ROOT / "knitwear_qc" / "install.py"
HOOKS_PATH = APP_ROOT / "knitwear_qc" / "hooks.py"
LOGIN_JS_PATH = APP_ROOT / "knitwear_qc" / "public" / "js" / "login_remember_me.js"


class _FakeDict(dict):
	def __getattr__(self, name):
		try:
			return self[name]
		except KeyError as exc:
			raise AttributeError(name) from exc

	def __setattr__(self, name, value):
		self[name] = value


class _FakeSessionObj:
	def __init__(self, initial_data=None):
		self.data = _FakeDict({"data": _FakeDict(initial_data or {})})
		self.update_calls = []

	def update(self, force=False):
		self.update_calls.append(force)


def _load_module(name, path):
	spec = importlib.util.spec_from_file_location(name, path)
	module = importlib.util.module_from_spec(spec)
	sys.modules[name] = module
	spec.loader.exec_module(module)
	return module


def _load_remember_me_module(fake_frappe):
	sys.modules["frappe"] = fake_frappe
	sys.modules["frappe.sessions"] = fake_frappe.sessions
	pkg = types.ModuleType("knitwear_qc")
	pkg.__path__ = [str(APP_ROOT / "knitwear_qc")]
	sys.modules["knitwear_qc"] = pkg
	return _load_module("knitwear_qc.remember_me", REMEMBER_ME_PATH)


def _make_fake_frappe():
	fake_frappe = types.ModuleType("frappe")
	fake_frappe._dict = _FakeDict
	fake_frappe.local = types.SimpleNamespace()
	fake_frappe.session = types.SimpleNamespace(user="Administrator")
	fake_frappe.form_dict = {}

	fake_sessions = types.ModuleType("frappe.sessions")

	def _get_expiry_in_seconds(expiry=None):
		if not expiry:
			return 612000
		parts = str(expiry).split(":")
		return (int(parts[0]) * 3600) + (int(parts[1]) * 60) + int(parts[2])

	fake_sessions.get_expiry_in_seconds = _get_expiry_in_seconds
	fake_frappe.sessions = fake_sessions
	return fake_frappe


class TestRememberMe(unittest.TestCase):
	def setUp(self):
		self._orig_frappe = sys.modules.get("frappe")
		self._orig_sessions = sys.modules.get("frappe.sessions")
		self._orig_pkg = sys.modules.get("knitwear_qc")
		self._orig_rm = sys.modules.get("knitwear_qc.remember_me")
		self._orig_install = sys.modules.get("knitwear_qc.install")
		self.fake_frappe = _make_fake_frappe()
		self.mod = _load_remember_me_module(self.fake_frappe)

	def tearDown(self):
		for key, orig in (
			("frappe", self._orig_frappe),
			("frappe.sessions", self._orig_sessions),
			("knitwear_qc", self._orig_pkg),
			("knitwear_qc.remember_me", self._orig_rm),
			("knitwear_qc.install", self._orig_install),
		):
			if orig is not None:
				sys.modules[key] = orig
			else:
				sys.modules.pop(key, None)

	def test_parse_remember_me(self):
		self.assertIsNone(self.mod.parse_remember_me(None))
		self.assertIsNone(self.mod.parse_remember_me(""))
		self.assertIsNone(self.mod.parse_remember_me("   "))
		self.assertTrue(self.mod.parse_remember_me("1"))
		self.assertTrue(self.mod.parse_remember_me(1))
		self.assertTrue(self.mod.parse_remember_me("true"))
		self.assertTrue(self.mod.parse_remember_me("YES"))
		self.assertTrue(self.mod.parse_remember_me("on"))
		self.assertFalse(self.mod.parse_remember_me("0"))
		self.assertFalse(self.mod.parse_remember_me(0))
		self.assertFalse(self.mod.parse_remember_me("false"))
		self.assertFalse(self.mod.parse_remember_me("no"))

	def test_on_session_creation_remember_me_true(self):
		session_obj = _FakeSessionObj({"session_expiry": "170:00"})
		self.fake_frappe.local.session_obj = session_obj
		self.fake_frappe.form_dict = {"remember_me": "1"}

		self.mod.on_session_creation(types.SimpleNamespace(user="Administrator"))

		self.assertEqual(session_obj.data.data["remember_me"], 1)
		self.assertEqual(session_obj.data.data["session_expiry"], "8760:00:00")
		self.assertEqual(session_obj.update_calls, [True])

		self.fake_frappe.local.session = {"user": "Administrator", "data": session_obj.data.data}
		self.fake_frappe.local.cookie_manager = types.SimpleNamespace(
			cookies={"sid": {"value": "abc", "max_age": 612000, "expires": "old"}}
		)

		self.mod.apply_remember_me_cookie()

		sid_cookie = self.fake_frappe.local.cookie_manager.cookies["sid"]
		self.assertEqual(sid_cookie["max_age"], 31536000)
		self.assertIsNone(sid_cookie["expires"])

	def test_on_session_creation_remember_me_false(self):
		session_obj = _FakeSessionObj({"session_expiry": "8760:00"})
		self.fake_frappe.local.session_obj = session_obj
		self.fake_frappe.form_dict = {"remember_me": 0}

		self.mod.on_session_creation(types.SimpleNamespace(user="Administrator"))

		self.assertEqual(session_obj.data.data["remember_me"], 0)
		self.assertEqual(session_obj.data.data["session_expiry"], "170:00:00")
		self.assertEqual(session_obj.update_calls, [True])

		self.fake_frappe.local.session = {"user": "Administrator", "data": session_obj.data.data}
		self.fake_frappe.local.cookie_manager = types.SimpleNamespace(
			cookies={"sid": {"value": "abc", "max_age": 612000, "expires": "old"}}
		)

		self.mod.apply_remember_me_cookie()

		sid_cookie = self.fake_frappe.local.cookie_manager.cookies["sid"]
		self.assertIsNone(sid_cookie["max_age"])
		self.assertIsNone(sid_cookie["expires"])

	def test_omitted_remember_me_preserves_default(self):
		session_obj = _FakeSessionObj({"session_expiry": "170:00"})
		self.fake_frappe.local.session_obj = session_obj
		self.fake_frappe.form_dict = {}

		self.mod.on_session_creation(types.SimpleNamespace(user="Administrator"))
		self.assertNotIn("remember_me", session_obj.data.data)
		# No flag: the session gets the normal 170h expiry, not the 1-year site default.
		self.assertEqual(session_obj.data.data["session_expiry"], "170:00:00")

		self.fake_frappe.local.session = {"user": "Administrator", "data": session_obj.data.data}
		self.fake_frappe.local.cookie_manager = types.SimpleNamespace(
			cookies={"sid": {"value": "abc", "max_age": 612000, "expires": "keep"}}
		)

		self.mod.apply_remember_me_cookie()

		sid_cookie = self.fake_frappe.local.cookie_manager.cookies["sid"]
		self.assertEqual(sid_cookie["max_age"], 612000)
		self.assertEqual(sid_cookie["expires"], "keep")

	def test_guest_session_ignored(self):
		session_obj = _FakeSessionObj({"session_expiry": "170:00"})
		self.fake_frappe.session.user = "Guest"
		self.fake_frappe.local.session_obj = session_obj
		self.fake_frappe.form_dict = {"remember_me": "1"}

		self.mod.on_session_creation(types.SimpleNamespace(user="Guest"))
		self.assertNotIn("remember_me", session_obj.data.data)
		self.assertEqual(session_obj.update_calls, [])

		self.fake_frappe.local.session = {"user": "Guest", "data": {"remember_me": 1}}
		self.fake_frappe.local.cookie_manager = types.SimpleNamespace(
			cookies={"sid": {"value": "guest", "max_age": 123, "expires": "keep"}}
		)
		self.mod.apply_remember_me_cookie()

		sid_cookie = self.fake_frappe.local.cookie_manager.cookies["sid"]
		self.assertEqual(sid_cookie["max_age"], 123)
		self.assertEqual(sid_cookie["expires"], "keep")

	def test_ensure_remember_me_session_expiry_upgrades_and_keeps_longer(self):
		set_calls = []
		cleared = []
		state = {"session_expiry": "170:00"}

		class _FakeDB:
			def exists(self, doctype, name):
				return doctype == "DocType" and name == "System Settings"

			def get_single_value(self, doctype, fieldname):
				return state[fieldname]

			def set_single_value(self, doctype, fieldname, value):
				set_calls.append((doctype, fieldname, value))
				state[fieldname] = value

		class _FakeCache:
			def delete_value(self, key):
				cleared.append(key)

		self.fake_frappe.db = _FakeDB()
		self.fake_frappe.cache = _FakeCache()
		install_mod = _load_module("knitwear_qc.install", INSTALL_PATH)

		install_mod.ensure_remember_me_session_expiry()
		self.assertEqual(set_calls, [("System Settings", "session_expiry", "8760:00")])
		self.assertEqual(cleared, ["system_settings"])

		# Longer expiry (2 years = 17520:00) must not be downgraded
		set_calls.clear()
		cleared.clear()
		state["session_expiry"] = "17520:00"
		install_mod.ensure_remember_me_session_expiry()
		self.assertEqual(set_calls, [])
		self.assertEqual(cleared, [])

	def test_static_hooks_and_frontend_contract(self):
		hooks_text = HOOKS_PATH.read_text(encoding="utf-8")
		self.assertIn('web_include_js = ["/assets/knitwear_qc/js/login_remember_me.js?v=7"]', hooks_text)
		self.assertIn('on_session_creation = "knitwear_qc.remember_me.on_session_creation"', hooks_text)
		self.assertIn("\"knitwear_qc.remember_me.apply_remember_me_cookie\"", hooks_text.split("after_request = ", 1)[1].split("\n", 1)[0])

		install_text = INSTALL_PATH.read_text(encoding="utf-8")
		# Raised once (install + one-time patch), never on every migrate.
		after_migrate_body = install_text.split("def after_migrate():", 1)[1]
		self.assertNotIn("ensure_remember_me_session_expiry()", after_migrate_body)
		self.assertIn("ensure_remember_me_session_expiry()", install_text.split("def after_install():", 1)[1].split("def after_migrate", 1)[0])
		patches_text = (INSTALL_PATH.parent / "patches.txt").read_text(encoding="utf-8")
		self.assertIn("knitwear_qc.patches.raise_session_expiry_for_remember_me", patches_text)

		js_text = LOGIN_JS_PATH.read_text(encoding="utf-8")
		self.assertIn("login_remember_me", js_text)
		self.assertIn("cx_login_saved_email", js_text)
		self.assertIn("cx_login_saved_password", js_text)
		self.assertIn("cx_login_remember_me", js_text)
		self.assertNotIn("encodeCredential", js_text)
		self.assertNotIn("decodeCredential", js_text)
		self.assertIn("login_rendered", js_text)
		import re

		storage_set_keys = set(re.findall(r"storageSet\(([^,\)]+),", js_text))
		self.assertEqual(
			storage_set_keys,
			{"key", "STORAGE_FLAG_KEY", "STORAGE_EMAIL_KEY"},
		)
		storage_remove_keys = set(re.findall(r"storageRemove\(([^,\)]+)\)", js_text))
		self.assertEqual(
			storage_remove_keys,
			{"key", "STORAGE_EMAIL_KEY", "LEGACY_PASSWORD_KEY"},
		)


if __name__ == "__main__":
	unittest.main()
