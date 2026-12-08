#!/usr/bin/env python3
"""汇总 slow_requests.log（knitwear_qc/request_timing.py 写的慢请求日志）。

	python3 scripts/slow_requests_report.py /path/to/logs/<site>/slow_requests.log*

按接口路径汇总：次数、平均/最大毫秒、总耗时，按总耗时从高到低列前 30 个。
"""

import collections
import json
import sys


def entries(paths):
	for path in paths:
		with open(path, encoding="utf-8", errors="replace") as f:
			for line in f:
				start = line.find("{")
				if start < 0:
					continue
				try:
					yield json.loads(line[start:])
				except ValueError:
					continue


def summarize(rows, top=30):
	by_path = collections.defaultdict(list)
	for row in rows:
		if isinstance(row, dict) and "path" in row and "ms" in row:
			by_path[row["path"]].append(int(row["ms"]))
	out = []
	for path, values in by_path.items():
		out.append({"path": path, "n": len(values), "avg": sum(values) // len(values), "max": max(values), "total": sum(values)})
	out.sort(key=lambda r: -r["total"])
	return out[:top]


def main(argv):
	if not argv:
		print(__doc__)
		return 1
	print("%6s %7s %7s %9s  %s" % ("次数", "平均ms", "最大ms", "总ms", "接口"))
	for r in summarize(entries(argv)):
		print("%6d %7d %7d %9d  %s" % (r["n"], r["avg"], r["max"], r["total"], r["path"]))
	return 0


if __name__ == "__main__":
	sys.exit(main(sys.argv[1:]))
