from accessories_management.domain.constants import ALL_ACCESSORY_ROLES

app_name = "accessories_management"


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


app_title = "Accessories Management"
app_publisher = "Warehouse Team"
app_description = "Factory accessories warehouse receiving, AQL 2.5 QC, trim card, putaway, issue, return, and 2D dashboard"
app_email = "it@example.com"
app_license = "MIT"

fixtures = [
	{
		"dt": "Role",
		"filters": [["name", "in", list(ALL_ACCESSORY_ROLES)]],
	}
]

app_include_js = [
	_shared_js("photo_compress.js?v=2"),
	_shared_js("photo_camera.js"),
	_shared_js("signature_compact.js"),
	"/assets/accessories_management/js/accessories_common.js?v=14",
	"/assets/accessories_management/js/accessories_home.js?v=5",
	"/assets/accessories_management/js/production_order_accessories.js?v=2",
]
# 辅料接收单 / 辅料质检单的表单脚本只在打开这两个表单时随表单加载（各自 doctype 目录下的 .js），
# 不再每个桌面页面都加载（以前 public/js 里各有一份相同的副本放在 app_include_js 里）。
app_include_js = _stamp_assets(app_include_js)

# 签名随签字接口一起发（压缩后的 PNG data URL），保存前在这里存成私有文件；
# 保存后把单据（含子表行）引用的私有签名/照片挂到单据上，有单据读权限的人才能打开（signature_store.py）
doc_events = {
	"Accessory Issue": {
		"before_validate": "accessories_management.signature_store.store_inline_signatures",
		"on_update": "accessories_management.signature_store.attach_private_files",
		"on_update_after_submit": "accessories_management.signature_store.attach_private_files",
	},
	"Accessory Return": {
		"before_validate": "accessories_management.signature_store.store_inline_signatures",
		"on_update": "accessories_management.signature_store.attach_private_files",
		"on_update_after_submit": "accessories_management.signature_store.attach_private_files",
	},
	"Accessory Quality Inspection": {
		"before_validate": "accessories_management.signature_store.store_inline_signatures",
		"on_update": "accessories_management.signature_store.attach_private_files",
		"on_update_after_submit": "accessories_management.signature_store.attach_private_files",
	},
	"Accessory Trim Card": {
		"before_validate": "accessories_management.signature_store.store_inline_signatures",
		"on_update": "accessories_management.signature_store.attach_private_files",
		"on_update_after_submit": "accessories_management.signature_store.attach_private_files",
	},
	"Accessory Defective Record": {
		"on_update": "accessories_management.signature_store.attach_private_files",
		"on_update_after_submit": "accessories_management.signature_store.attach_private_files",
	},
}


after_install = "accessories_management.install.after_install"
after_migrate = "accessories_management.install.after_migrate"
