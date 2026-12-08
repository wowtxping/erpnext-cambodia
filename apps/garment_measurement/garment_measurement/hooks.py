app_name = "garment_measurement"


def _stamp_assets(urls):
	"""Add each file's content hash to its /assets URL (h=...).

	nginx serves /assets without Cache-Control, so phones reuse a cached copy for
	days unless the URL changes. A hand-bumped ?v= is easy to forget; the hash
	changes by itself whenever the file does. Works for any app of this bench
	(see _shared_js). Kept identical in every app's hooks.py
	(tests/test_asset_stamp.py checks this).
	"""
	import hashlib
	import os

	here = os.path.dirname(os.path.abspath(__file__))  # <bench>/apps/<app>/<app>
	apps_dir = os.path.dirname(os.path.dirname(here))
	stamped = []
	for url in urls:
		path = url.split("?", 1)[0]
		parts = path.split("/", 3)  # ["", "assets", "<app>", "<file>"]
		if len(parts) == 4 and parts[0] == "" and parts[1] == "assets" and ".." not in path:
			base = here if parts[2] == app_name else os.path.join(apps_dir, parts[2], parts[2])
			try:
				with open(os.path.join(base, "public", parts[3]), "rb") as f:
					digest = hashlib.sha1(f.read()).hexdigest()[:10]
				url += ("&" if "?" in url else "?") + "h=" + digest
			except OSError:
				pass
		stamped.append(url)
	return stamped


def _shared_js(name):
	"""URL of a shared helper script (signature_compact.js, photo_compress.js).

	Every app ships an identical copy (scripts/sync_shared_js.py) because the apps
	install independently, but the desk only needs one. All apps on the bench pick
	the same copy (the alphabetically first app that has it), so every include is
	the same URL and the browser downloads it once; the script returns early when
	it has already run. Kept identical in every app's hooks.py.
	"""
	import os

	here = os.path.dirname(os.path.abspath(__file__))  # <bench>/apps/<app>/<app>
	apps_dir = os.path.dirname(os.path.dirname(here))
	owner = app_name
	try:
		for app in sorted(os.listdir(apps_dir)):
			if os.path.isfile(os.path.join(apps_dir, app, app, "public", "js", name.split("?", 1)[0])):
				owner = app
				break
	except OSError:
		pass
	return "/assets/%s/js/%s" % (owner, name)


app_title = "Garment Measurement"
app_publisher = "Production Team"
app_description = "Garment size specifications and measurement inspections"
app_email = "it@example.com"
app_license = "MIT"

required_apps = ["accessories_management"]
before_install = "garment_measurement.install.ensure_roles"
after_install = "garment_measurement.install.after_install"
after_migrate = "garment_measurement.install.after_migrate"

doc_events = {
	"Production Order": {
		"validate": "garment_measurement.breakdown.sync_order_quantity",
	},
}
app_include_js = [
	"/assets/garment_measurement/js/production_order_measurement.js?v=5",
	"/assets/garment_measurement/js/size_chart_setup.js",
	"/assets/garment_measurement/js/measurement_entry.js",
]
app_include_js = _stamp_assets(app_include_js)
