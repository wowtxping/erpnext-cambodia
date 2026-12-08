"""慢请求日志：每个请求超过阈值（默认 500 ms）就记一行到 logs/<站点>/slow_requests.log。

用来找真正慢的接口：跑一周后按 path 汇总就知道该优化哪里。
- 阈值：site_config.json 里 `slow_request_ms`（整数毫秒，默认 500；设 0 关闭）。
- 每行一个 JSON：时间、用户、方法、路径（/api/method/... 即接口名）、状态码、毫秒、返回字节数、SQL 条数。
- 只读 frappe.local，不查库，出错也不影响请求本身。

before_request 记开始时间，after_request 算耗时（hooks.py）。
汇总：python3 scripts/slow_requests_report.py logs/<站点>/slow_requests.log*
"""

import json
import logging
import time

import frappe

DEFAULT_SLOW_MS = 500


def start_timer(*args, **kwargs):
	frappe.local.erp_request_start = time.perf_counter()


def _threshold():
	try:
		return int(frappe.conf.get("slow_request_ms", DEFAULT_SLOW_MS))
	except (TypeError, ValueError):
		return DEFAULT_SLOW_MS


def _logger():
	logger = frappe.logger("slow_requests", allow_site=True, max_size=2_000_000, file_count=5)
	logger.setLevel(logging.INFO)
	return logger


def build_entry(request, response, ms):
	entry = {
		"user": getattr(getattr(frappe.local, "session", None), "user", None) or "",
		"method": getattr(request, "method", "") or "",
		"path": (getattr(request, "path", "") or "")[:200],
		"status": getattr(response, "status_code", None),
		"ms": int(ms),
	}
	try:
		length = response.calculate_content_length() if response is not None else None
	except Exception:
		length = None
	if length is not None:
		entry["bytes"] = int(length)
	db = getattr(frappe.local, "db", None)
	if db is not None and hasattr(db, "transaction_writes"):
		entry["writes"] = int(db.transaction_writes or 0)
	if db is not None and getattr(db, "_query_count", None) is not None:
		entry["queries"] = int(db._query_count)
	return entry


def log_slow_request(response=None, request=None):
	start = getattr(frappe.local, "erp_request_start", None)
	if start is None:
		return
	frappe.local.erp_request_start = None
	try:
		limit = _threshold()
		ms = (time.perf_counter() - start) * 1000
		if limit <= 0 or ms < limit:
			return
		request = request if request is not None else getattr(frappe.local, "request", None)
		_logger().info(json.dumps(build_entry(request, response, ms), ensure_ascii=False))
	except Exception:
		pass
