"""旧的外发签收链接 /transit_sign?t=… 已停用（v1.3.41）：只显示停用说明，不查任何单据。"""

no_cache = 1
sitemap = 0


def get_context(context):
	context.no_cache = 1
	return context
