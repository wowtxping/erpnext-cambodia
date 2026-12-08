app_name = "knitwear_piece_rate"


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


app_title = "Knitwear Piece Rate"
app_publisher = "EXAMPLE KNITWEAR CO., LTD."
app_description = "Style piece rate approval and production piece cost locking"
app_email = "it@example.com"
app_license = "MIT"

fixtures = [
	{
		"dt": "Role",
		"filters": [
			[
				"name",
				"in",
				[
					"Piece Rate Knitting Supervisor",
					"Piece Rate Linking Supervisor",
					"Piece Rate Finishing Supervisor",
					"Piece Rate Manager",
					"Piece Rate Cost User",
					"Piece Rate Requester",
				],
			]
		],
	}
]

permission_query_conditions = {
	"Style Piece Rate Approval": (
		"knitwear_piece_rate.knitwear_piece_rate.doctype.style_piece_rate_approval."
		"style_piece_rate_approval.get_permission_query_conditions"
	),
}

has_permission = {
	"Style Piece Rate Approval": (
		"knitwear_piece_rate.knitwear_piece_rate.doctype.style_piece_rate_approval."
		"style_piece_rate_approval.has_permission"
	),
}

# Shared photo compression used by the sample photo camera.
app_include_js = [
	_shared_js("photo_compress.js?v=2"),
	_shared_js("photo_camera.js"),
	_shared_js("signature_compact.js"),
]
app_include_js = _stamp_assets(app_include_js)

# 签名字段（Signature，存 data URL）改动时压成 2 位灰度 PNG；照片是私有文件，保存后挂到单据上（signature_store.py）
doc_events = {
	"Style Piece Rate Approval": {
		"before_validate": "knitwear_piece_rate.signature_store.store_inline_signatures",
		"on_update": "knitwear_piece_rate.signature_store.attach_private_files",
		"on_update_after_submit": "knitwear_piece_rate.signature_store.attach_private_files",
	},
}


after_install = "knitwear_piece_rate.install.after_install"
after_migrate = "knitwear_piece_rate.install.after_migrate"
