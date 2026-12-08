import csv
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "fixtures" / "customisations.json"
TRANSLATIONS = ROOT / "apps" / "knitwear_qc" / "knitwear_qc" / "translations"
CONTEXT = "QC Panel Defect"
KHMER = re.compile(r"[ក-៿]")


def _location_options() -> list[str]:
	data = json.loads(FIXTURES.read_text(encoding="utf-8"))
	child = next(d for d in data["DocType"] if d["name"] == CONTEXT)
	field = next(f for f in child["fields"] if f["fieldname"] == "location")
	return [o for o in field["options"].split("\n") if o.strip()]


def _rows(lang: str) -> dict[str, str]:
	with open(TRANSLATIONS / f"{lang}.csv", encoding="utf-8", newline="") as f:
		return {r[0]: r[1] for r in csv.reader(f) if len(r) == 3 and r[2] == CONTEXT}


class PanelDefectLocationTranslationTests(unittest.TestCase):
	def test_every_location_has_english_and_khmer_for_english_users(self):
		en = _rows("en")
		for opt in _location_options():
			self.assertIn(opt, en, opt)
			text = en[opt]
			self.assertRegex(text, r"^[A-Z][A-Za-z ]+ ", opt)
			self.assertTrue(KHMER.search(text), opt)
			self.assertFalse(re.search(r"[一-鿿]", text), opt)

	def test_khmer_users_get_khmer_first(self):
		km = _rows("km")
		en = _rows("en")
		for opt in _location_options():
			self.assertIn(opt, km, opt)
			self.assertTrue(KHMER.match(km[opt]), opt)
			khmer_part = en[opt][KHMER.search(en[opt]).start():]
			self.assertTrue(km[opt].startswith(khmer_part), opt)

	def test_translations_are_scoped_to_child_table(self):
		# 「领」「其他」「整件」等是常用词，只对 QC Panel Defect（和特殊工序报告的同款疵点子表）生效，不影响系统其它地方。
		for lang in ("en", "km"):
			with open(TRANSLATIONS / f"{lang}.csv", encoding="utf-8", newline="") as f:
				for r in csv.reader(f):
					if r and r[0] in _location_options():
						self.assertEqual(len(r), 3, r)
						self.assertIn(r[2], (CONTEXT, "QC Special Process Defect"), r)

	def test_chinese_users_unchanged(self):
		zh = TRANSLATIONS / "zh.csv"
		text = zh.read_text(encoding="utf-8") if zh.exists() else ""
		for opt in _location_options():
			self.assertNotIn(opt + ",", text)


if __name__ == "__main__":
	unittest.main()
