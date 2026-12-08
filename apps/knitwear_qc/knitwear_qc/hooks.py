from knitwear_qc.qc_group import SPECIAL_PROCESS_DOCTYPES as QC_SPECIAL_PROCESS_DOCTYPES
from knitwear_qc.qc_report_signature import REPORT_DOCTYPES as QC_REPORT_DOCTYPES

app_name = "knitwear_qc"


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


app_title = "Knitwear QC"
app_publisher = "EXAMPLE KNITWEAR CO., LTD."
app_description = "Realtime quality dashboards for EXAMPLE"
app_email = "it@example.com"
app_license = "MIT"

app_include_css = [
	"/assets/knitwear_qc/css/quality_meeting.css?v=5",
	"/assets/knitwear_qc/css/knitwear_desktop.css",
]
app_include_css = _stamp_assets(app_include_css)
app_include_js = [
	"/assets/knitwear_qc/js/knitwear_desktop.js",
	_shared_js("photo_compress.js?v=2"),
	_shared_js("photo_camera.js"),
	"/assets/knitwear_qc/js/production_order_picker.js?v=1",
	_shared_js("signature_compact.js"),
	"/assets/knitwear_qc/js/qc_report_signature.js?v=1",
	"/assets/knitwear_qc/js/quality_meeting_start.js?v=1",
	"/assets/knitwear_qc/js/draft_back_guard.js?v=2",
	"/assets/knitwear_qc/js/qc_inspector_home.js?v=12",
	"/assets/knitwear_qc/js/qc_report_defects.js?v=2",
	"/assets/knitwear_qc/js/qc_report_khmer.js?v=1",
	"/assets/knitwear_qc/js/qc_special_process.js?v=1",
	"/assets/knitwear_qc/js/version_guard.js",
]
app_include_js = _stamp_assets(app_include_js)
web_include_js = ["/assets/knitwear_qc/js/login_remember_me.js?v=7"]
web_include_js = _stamp_assets(web_include_js)

on_session_creation = "knitwear_qc.remember_me.on_session_creation"
# 页面实际加载的版本（version_guard.js 用它和服务器版本比较）
extend_bootinfo = [
	"knitwear_qc.client_version.extend_bootinfo",
	"knitwear_qc.desktop_apps.extend_bootinfo",
]
# Khmer 用户：通用界面英文，只有 QC 单据显示柬文（见 khmer_ui.py）
# 慢请求日志（> site_config slow_request_ms，默认 500 ms）→ logs/<站点>/slow_requests.log（request_timing.py）
before_request = ["knitwear_qc.request_timing.start_timer", "knitwear_qc.khmer_ui.install"]
before_job = ["knitwear_qc.khmer_ui.install"]
after_request = ["knitwear_qc.remember_me.apply_remember_me_cookie", "knitwear_qc.request_timing.log_slow_request"]

doc_events = {
	"Quality Inspection": {
		# 签名随保存请求一起发（data URL），这里压缩并存成文件
		"before_validate": "knitwear_qc.signature_store.store_inline_signatures",
		"validate": [
			"knitwear_qc.qc_dashboards.doctype.quality_meeting.quality_meeting.keep_legacy_meetings_in_history",
			"knitwear_qc.qc_group.set_qc_group",
		],
		# 照片/签名是私有文件：保存后挂到质检单上（含 QC Defect Log 等子表行的照片）
		"on_update": "knitwear_qc.signature_store.attach_private_files",
		"on_submit": "knitwear_qc.realtime.notify_update",
		"on_cancel": "knitwear_qc.realtime.notify_update",
		"on_update_after_submit": [
			"knitwear_qc.signature_store.attach_private_files",
			"knitwear_qc.realtime.notify_update",
		],
		"on_trash": "knitwear_qc.realtime.notify_update",
		"before_submit": "knitwear_qc.qc_report_signature.require_qc_signature",
	},
	**{
		doctype: {
			"before_validate": "knitwear_qc.signature_store.store_inline_signatures",
			"validate": "knitwear_qc.qc_group.set_qc_group",
			"before_submit": "knitwear_qc.qc_report_signature.require_qc_signature",
			"on_update": "knitwear_qc.signature_store.attach_private_files",
			"on_update_after_submit": "knitwear_qc.signature_store.attach_private_files",
		}
		for doctype in QC_REPORT_DOCTYPES
	},
	# 特殊工序抽查 / 全检：质检分组（签名在各自 controller 里）
	**{
		doctype: {
			"before_validate": "knitwear_qc.signature_store.store_inline_signatures",
			"validate": "knitwear_qc.qc_group.set_qc_group",
			"on_update": "knitwear_qc.signature_store.attach_private_files",
			"on_update_after_submit": "knitwear_qc.signature_store.attach_private_files",
		}
		for doctype in QC_SPECIAL_PROCESS_DOCTYPES
	},
}

after_install = "knitwear_qc.install.after_install"
after_migrate = "knitwear_qc.install.after_migrate"
