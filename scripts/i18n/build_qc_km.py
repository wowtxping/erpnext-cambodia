"""生成 apps/knitwear_qc/knitwear_qc/translations/km.csv（QC 检查类单据的柬文）。

范围：质检单 Quality Inspection（自定义字段）、18 类 QC 巡检报告和它们的子表，
辅料检验单、纱线检验单（含疵点子表、检验面板和签名/拍照对话框）。
- 字段名 / 选项 / 说明：第三列 context = DocType，只在这些单据上生效。
- 检查项目（check_item 的预填文字）和单据上的按钮提示：不带 context。

用法：python3 scripts/i18n/build_qc_km.py        # 写 km.csv
      python3 scripts/i18n/build_qc_km.py --check # 只检查有没有漏翻
"""

import csv
import io
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "i18n"))
sys.path.insert(0, str(ROOT / "apps" / "knitwear_qc"))

from qc_km_terms import TERMS, UI  # noqa: E402

FIXTURES = ROOT / "fixtures" / "customisations.json"
OUT = ROOT / "apps" / "knitwear_qc" / "knitwear_qc" / "translations" / "km.csv"
JS_DIR = ROOT / "apps" / "knitwear_qc" / "knitwear_qc" / "public" / "js"
JS_FILES = ("qc_report_defects.js", "qc_report_signature.js", "signature_compact.js", "photo_compress.js", "qc_special_process.js")
CJK = re.compile(r"[一-鿿]")
EXTRA_DOCTYPES = ("Quality Inspection", "QC Defect Log")
# 辅料 / 纱线检验单（app 内的 DocType JSON）
APP_DOCTYPES = {
	"Accessory Quality Inspection": "apps/accessories_management/accessories_management/accessories_management/doctype/accessory_quality_inspection/accessory_quality_inspection.json",
	"Accessory Defect Log": "apps/accessories_management/accessories_management/accessories_management/doctype/accessory_defect_log/accessory_defect_log.json",
	"Yarn Quality Inspection": "apps/yarn_management/yarn_management/yarn_management/doctype/yarn_quality_inspection/yarn_quality_inspection.json",
	"Yarn Defect Log": "apps/yarn_management/yarn_management/yarn_management/doctype/yarn_defect_log/yarn_defect_log.json",
	# 特殊工序抽查 / 全检报告（knitwear_qc 应用内）
	"QC Special Process Spot Check": "apps/knitwear_qc/knitwear_qc/qc_dashboards/doctype/qc_special_process_spot_check/qc_special_process_spot_check.json",
	"QC Special Process Full Inspection": "apps/knitwear_qc/knitwear_qc/qc_dashboards/doctype/qc_special_process_full_inspection/qc_special_process_full_inspection.json",
	"QC Special Process Item": "apps/knitwear_qc/knitwear_qc/qc_dashboards/doctype/qc_special_process_item/qc_special_process_item.json",
	"QC Special Process Defect": "apps/knitwear_qc/knitwear_qc/qc_dashboards/doctype/qc_special_process_defect/qc_special_process_defect.json",
}
APP_JS = (
	"apps/accessories_management/accessories_management/accessories_management/doctype/accessory_quality_inspection/accessory_quality_inspection.js",
	"apps/accessories_management/accessories_management/public/js/accessories_common.js",
	"apps/yarn_management/yarn_management/yarn_management/doctype/yarn_quality_inspection/yarn_quality_inspection.js",
	"apps/yarn_management/yarn_management/public/js/yarn_common.js",
)
# 检验单状态 / 判定（statusPill 显示时用 __() 翻译）
STATUS_VALUES = ("草稿", "待QA审核", "合格", "不合格", "特采放行", "通过", "未填", "全部")


def report_doctypes():
	src = (ROOT / "apps/knitwear_qc/knitwear_qc/qc_report_signature.py").read_text(encoding="utf-8")
	block = src.split("REPORT_DOCTYPES = (", 1)[1].split(")", 1)[0]
	return re.findall(r'"([^"]+)"', block)


def collect():
	"""Return ordered list of (source, context) that must have a Khmer translation."""
	data = json.loads(FIXTURES.read_text(encoding="utf-8"))
	doctypes = {d["name"]: d for d in data["DocType"]}
	scope = []
	for name in report_doctypes():
		scope.append(name)
		for f in doctypes[name]["fields"]:
			if f["fieldtype"] == "Table" and f["options"] not in scope:
				scope.append(f["options"])
	out = []

	def add(text, ctx):
		if text and CJK.search(text) and (text, ctx) not in out:
			out.append((text, ctx))

	def add_field(f, ctx):
		add(f.get("label"), ctx)
		add(f.get("description"), ctx)
		if f.get("fieldtype") == "Select":
			for o in (f.get("options") or "").split("\n"):
				add(o, ctx)

	for name in scope:
		for f in doctypes[name]["fields"]:
			add_field(f, name)
	for cf in data["Custom Field"]:
		if cf["dt"] in EXTRA_DOCTYPES:
			add_field(cf, cf["dt"])
	for name, rel in APP_DOCTYPES.items():
		for f in json.loads((ROOT / rel).read_text(encoding="utf-8"))["fields"]:
			add_field(f, name)
	for ps in data["Property Setter"]:
		if ps["doc_type"] in EXTRA_DOCTYPES and ps["property"] in ("label", "description", "options"):
			for v in (ps["value"] or "").split("\n") if ps["property"] == "options" else [ps["value"]]:
				add(v, ps["doc_type"])
	ui = []

	def add_js(src):
		src = re.sub(r"(?m)^\s*//.*$", "", src)
		for m in re.finditer(r"__\(\s*([\"'`])((?:(?!\1).)*?)\1", src):
			if CJK.search(m.group(2)) and m.group(2) not in ui:
				ui.append(m.group(2))

	for cs in data["Client Script"]:
		if cs["dt"] == "Quality Inspection" and cs.get("view", "Form") == "Form":
			add_js(cs["script"])
	for name in JS_FILES:
		add_js((JS_DIR / name).read_text(encoding="utf-8"))
	for rel in APP_JS:
		add_js((ROOT / rel).read_text(encoding="utf-8"))
	for v in STATUS_VALUES:
		if v not in ui:
			ui.append(v)
	return out, ui


def check_items():
	"""预填的检查项目：质检单阶段模板（install.py）+ 各巡检报告的 checklist（scripts/db）。"""
	import ast

	items = []
	src = (ROOT / "apps/knitwear_qc/knitwear_qc/install.py").read_text(encoding="utf-8")
	block = src.split("COMMON_STAGE_CHECKS = (", 1)[1].split("\n\n\ndef ", 1)[0]
	for node in ast.walk(ast.parse("x = (" + block)):
		if isinstance(node, ast.Constant) and isinstance(node.value, str) and CJK.search(node.value):
			if not node.value.endswith(("Knitting", "Linking", "In-line", "Initial", "Finishing", "Prefinal", "Final")):
				items.append(node.value)
	for path in sorted((ROOT / "scripts" / "db").glob("qc_reports_*.py")):
		text = path.read_text(encoding="utf-8")
		m = re.search(r"\nREPORTS = (\[.*?\n\]|\{.*?\n\})", text, re.S)
		if not m:
			continue
		for node in ast.walk(ast.parse(m.group(1))):
			if isinstance(node, ast.List) and all(isinstance(e, ast.Constant) for e in node.elts):
				items += [e.value for e in node.elts if isinstance(e.value, str) and CJK.search(e.value)]
	return list(dict.fromkeys(items))


# 柬文用户：先柬文、后中文（2026-12-05 Ping：方便主管用中文教员工）
SEP = " / "


ZH_OVERRIDE = {
	"疵品 No. Garment No.": "疵品编号",
	"退回原因 Reason（选填 optional）": "退回原因（选填）",
	"-- 选择质检模板 Select Template --": "-- 选择质检模板 --",
}


def zh_part(src):
	"""源字符串里的中文部分：去掉「中文 / English」「中文 English」里的英文。"""
	if src in ZH_OVERRIDE:
		return ZH_OVERRIDE[src]
	if not CJK.search(src):
		return ""
	tokens = src.split(" ")
	last = max(i for i, t in enumerate(tokens) if CJK.search(t))
	for j in range(last + 1, len(tokens)):
		if re.match(r"[A-Za-z]", tokens[j]):
			return " ".join(tokens[:j]).rstrip(" /")
	return src.strip()


def bilingual(src, km):
	zh = zh_part(src)
	return km + SEP + zh if zh and zh != km else km


def build():
	fields, ui = collect()
	ui = ui + [t for t in check_items() if t not in ui]
	missing = [t for t, _ in fields if t not in TERMS] + [t for t in ui if t not in UI and t not in TERMS]
	rows = [(t, TERMS[t], ctx) for t, ctx in fields if t in TERMS]
	# 检查项目 + 词表里其它条目：不带 context（check_item 是数据，前端用 __() 显示）
	# 质检单检验项目的结果（Quality Inspection Reading.value / reading_value）
	for t in ("接受 Accept", "不接受 Reject"):
		rows.append((t, TERMS[t], "Quality Inspection Reading"))
	# 辅料 / 纱线检验单的「添加疵品」是加一件辅料 / 一包纱，不是一件衣服
	rows.append(("添加疵品", "បន្ថែមដុំខូច", "Accessory Quality Inspection"))
	rows.append(("添加疵品", "បន្ថែមបាវខូច", "Yarn Quality Inspection"))
	done = {t for t, _ in fields}
	rows += [(t, k, "") for t, k in TERMS.items() if t not in done]
	rows += [(t, UI.get(t) or TERMS[t], "") for t in ui if t in UI or t in TERMS]
	rows += [(t, k, "") for t, k in UI.items() if t not in ui]
	seen, uniq = set(), []
	for r in rows:
		if (r[0], r[2]) not in seen:
			seen.add((r[0], r[2]))
			uniq.append(r)
	buf = io.StringIO()
	w = csv.writer(buf, lineterminator="\n")
	for src, km, ctx in uniq:
		w.writerow((src, bilingual(src, km), ctx))
	return buf.getvalue(), sorted(set(missing))


if __name__ == "__main__":
	body, missing = build()
	if missing:
		print("缺柬文翻译 / missing Khmer:")
		for m in missing:
			print("  ", m)
		sys.exit(1)
	if "--check" in sys.argv:
		ok = OUT.exists() and OUT.read_text(encoding="utf-8") == body
		print("km.csv up to date" if ok else "km.csv 需要重新生成")
		sys.exit(0 if ok else 1)
	OUT.write_text(body, encoding="utf-8")
	print("wrote", OUT.relative_to(ROOT), body.count("\n"), "rows")
