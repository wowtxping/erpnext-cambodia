"""Client code fingerprint for the desk / installed PWA.

The desk keeps code in memory and in localStorage for as long as the window
lives: form scripts sit in `locals.DocType`, Page scripts in `_page:<name>`,
and an installed PWA on a phone is rarely really closed. After a deploy those
devices keep running the old code. public/js/version_guard.js asks
`get_client_version` on open / return to the foreground and reloads the page once
when it differs from the version the page was rendered with (`extend_bootinfo`).

The fingerprint covers everything a deploy can change on the client:
- the desk asset build (mtime of sites/assets/assets.json),
- app_include_js / app_include_css as rendered (custom apps stamp each URL with
  the file's content hash in hooks.py, so a changed file changes the list),
- every installed app's form scripts (`*/doctype/*/*.js`) and Page files
  (`*/page/*/*.js|html|css|json`),
- Client Script records (count + latest modified).

Code changes need a restart, so the file hash is computed once per process.
"""

import glob
import hashlib
import json
import os

import frappe

_CODE_HASH_CACHE = {}
_CODE_PATTERNS = (
	os.path.join("*", "doctype", "*", "*.js"),
	os.path.join("*", "page", "*", "*.js"),
	os.path.join("*", "page", "*", "*.html"),
	os.path.join("*", "page", "*", "*.css"),
	os.path.join("*", "page", "*", "*.json"),
)


def _code_files_hash(apps):
	key = tuple(apps)
	if key in _CODE_HASH_CACHE:
		return _CODE_HASH_CACHE[key]
	digest = hashlib.sha1()
	for app in apps:
		try:
			app_path = frappe.get_app_path(app)
		except Exception:
			continue
		files = set()
		for pattern in _CODE_PATTERNS:
			files.update(glob.glob(os.path.join(app_path, pattern)))
		for path in sorted(files):
			try:
				with open(path, "rb") as f:
					content = f.read()
			except OSError:
				continue
			digest.update(os.path.relpath(path, app_path).encode("utf-8"))
			digest.update(b"\0")
			digest.update(hashlib.sha1(content).digest())
		digest.update(b"\n" + app.encode("utf-8") + b"\n")
	value = digest.hexdigest()
	_CODE_HASH_CACHE[key] = value
	return value


def _asset_build_marker():
	# Same source as frappe.utils.get_build_version, minus its random fallback:
	# a value that changes on every call would make every client reload.
	try:
		return str(os.path.getmtime(os.path.join(frappe.local.sites_path, "assets", "assets.json")))
	except Exception:
		return ""


def _client_script_marker():
	try:
		row = frappe.db.sql("select count(*), max(modified) from `tabClient Script`")
		return "%s|%s" % (row[0][0], row[0][1])
	except Exception:
		return ""


def compute_client_version():
	apps = list(frappe.get_installed_apps())
	parts = {
		"build": _asset_build_marker(),
		"js": list(frappe.get_hooks("app_include_js") or []),
		"css": list(frappe.get_hooks("app_include_css") or []),
		"conf_js": list(frappe.conf.get("app_include_js") or []),
		"code": _code_files_hash(apps),
		"client_scripts": _client_script_marker(),
	}
	raw = json.dumps(parts, sort_keys=True, default=str).encode("utf-8")
	return hashlib.sha1(raw).hexdigest()[:16]


def extend_bootinfo(bootinfo):
	"""The version this page is rendered with; version_guard.js compares it with the server's.

	extend_bootinfo runs on every desk load (not cached with the session boot).
	"""
	try:
		bootinfo["ss_client_version"] = compute_client_version()
	except Exception:
		# never break the desk boot; the guard falls back to its first server reply
		bootinfo["ss_client_version"] = ""


@frappe.whitelist(methods=["GET"])
def get_client_version():
	# API responses already carry Cache-Control: no-store (frappe.app).
	return {"version": compute_client_version()}
