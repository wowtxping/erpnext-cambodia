"""Khmer（km）用户：通用界面走英文，只有 QC 单据显示柬文。

Frappe / ERPNext 官方自带 km 翻译（ERPNext 约 86%），Ping 要求柬文用户的通用界面
保持英文，所以 km 语言只加载本仓库 app 自己的 translations/km.csv（QC 检查类单据：
质检单 + 18 类巡检报告），官方 km 翻译、国家/币种的柬文名都不加载。

通过 before_request / before_job 钩子替换 frappe.translate.get_all_translations；
其它语言（en / zh …）完全走原逻辑。部署后要 `bench clear-cache`，清掉旧的翻译缓存。
"""

import frappe

KHMER = "km"
# 只加载这些 app 的 km.csv
KHMER_APPS = ("knitwear_qc",)


def get_khmer_translations() -> dict[str, str]:
	from frappe.translate import get_translations_from_csv, get_user_translations

	translations: dict[str, str] = {}
	installed = set(frappe.get_installed_apps(_ensure_on_bench=True))
	for app in KHMER_APPS:
		if app in installed:
			translations.update(get_translations_from_csv(KHMER, app) or {})
	try:
		translations.update(get_user_translations(KHMER))
	except Exception:
		pass
	return translations


def install(*args, **kwargs):
	import frappe.translate as translate

	if getattr(translate.get_all_translations, "_khmer_ui", False):
		return
	original = translate.get_all_translations

	def get_all_translations(lang: str) -> dict[str, str]:
		if lang != KHMER:
			return original(lang)
		try:
			return frappe.cache.hget(
				translate.MERGED_TRANSLATION_KEY, lang, generator=get_khmer_translations
			)
		except Exception:
			return get_khmer_translations()

	get_all_translations._khmer_ui = True
	get_all_translations.__wrapped__ = original
	translate.get_all_translations = get_all_translations
