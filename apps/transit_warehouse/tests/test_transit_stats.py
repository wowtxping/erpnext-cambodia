import json
import pathlib
import sys
import unittest

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))

from transit_warehouse.domain import rules, stats  # noqa: E402

PKG = APP_ROOT / "transit_warehouse"
PAGE_DIR = PKG / "transit_warehouse" / "page" / "transit_stats"


def disp(name, stage, group, qty, received=0, transferred=0, style="S1", process="缝盘", time="2026-12-03 09:00:00",
		sign="已签收", from_group=None):
	return {
		"name": name, "stage": stage, "work_group": group, "qty": qty, "received_qty": received,
		"transferred_qty": transferred, "owed_qty": qty - received - transferred, "style_no": style,
		"production_order": "PO-" + style, "work_process": process, "dispatch_time": time, "sign_status": sign,
		"from_group": from_group, "customer": "CUS",
	}


def rcpt(name, dispatch, stage, group, qty, style="S1", process="缝盘", time="2026-12-04 10:00:00"):
	return {"name": name, "dispatch": dispatch, "stage": stage, "work_group": group, "qty": qty, "style_no": style,
		"production_order": "PO-" + style, "work_process": process, "receipt_time": time}


ROWS = [
	disp("WF-1", "缝盘", "C", 300, received=100, transferred=120),
	disp("WF-2", "缝盘", "12", 120, received=20, from_group="C", time="2026-12-04 08:00:00"),
	disp("WF-3", "缝盘", "C", 200, style="S2", process="上领", sign="在途"),
	disp("WF-4", "织机", "A", 50, received=50, process="织片"),
]


class TestBatch(unittest.TestCase):
	def test_net_sent_equals_received_plus_owed(self):
		t = stats.totals(stats.batch_facts(ROWS))
		self.assertEqual(t["count"], 4)
		self.assertEqual(t["sent"], 180 + 120 + 200 + 50)  # 转出不重复算
		self.assertEqual(t["received"], 170)
		self.assertEqual(t["owed"], 80 + 100 + 200)
		self.assertEqual(t["sent"], t["received"] + t["owed"])
		self.assertEqual(t["transit"], 200)
		self.assertEqual(t["transferred"], 120)
		self.assertEqual(t["rate"], round(170 * 100 / 550, 1))

	def test_status_filter(self):
		self.assertEqual([f["ref"] for f in stats.batch_facts(ROWS, rules.FILTER_DONE)], ["WF-4"])
		self.assertEqual(len(stats.batch_facts(ROWS, rules.FILTER_OPEN)), 3)

	def test_tree_group_style_process(self):
		tree = stats.build_tree(stats.batch_facts(ROWS), ["work_group", "style", "work_process"], process_order=["织片", "缝盘", "上领"])
		self.assertEqual([n["key"] for n in tree], ["织机 · A", "缝盘 · C", "缝盘 · 12"])  # 先类别，再组别选择器顺序
		c = tree[1]
		self.assertEqual(c["totals"]["owed"], 280)
		self.assertEqual([n["key"] for n in c["children"]], ["S2", "S1"])  # 欠多的在上
		leaf = c["children"][0]["children"][0]
		self.assertEqual(leaf["path"], {"work_group": "缝盘 · C", "style": "S2", "work_process": "上领"})
		self.assertEqual(leaf["children"], [])
		self.assertEqual(len(stats.match_path(stats.batch_facts(ROWS), leaf["path"])), 1)

	def test_leaf_expands_into_dates_oldest_first(self):
		rows = ROWS + [disp("WF-5", "缝盘", "C", 80, received=30, style="S2", process="上领", time="2026-12-01 10:00:00"),
			disp("WF-6", "缝盘", "C", 20, style="S2", process="上领", time="2026-12-03 15:00:00")]
		facts = stats.batch_facts(rows)
		tree = stats.build_tree(facts, ["work_group", "style"])
		c_s2 = [n for n in tree if n["key"] == "缝盘 · C"][0]["children"][0]
		self.assertEqual(c_s2["key"], "S2")
		self.assertNotIn("days", [n for n in tree if n["key"] == "缝盘 · C"][0])  # only leaves
		self.assertEqual([(d["day"], d["count"], d["sent"]) for d in c_s2["days"]],
			[("2026-12-01", 1, 80), ("2026-12-03", 2, 220)])
		self.assertEqual(sum(d["sent"] for d in c_s2["days"]), c_s2["totals"]["sent"])
		path = dict(c_s2["path"], day="2026-12-03")
		self.assertEqual(sorted(f["ref"] for f in stats.match_path(facts, path)), ["WF-3", "WF-6"])
		self.assertEqual(stats.all_days(facts), ["2026-12-01", "2026-12-03", "2026-12-04"])

	def test_no_date_rows_when_date_is_a_dimension_or_export(self):
		facts = stats.batch_facts(ROWS)
		leaf = stats.build_tree(facts, ["work_group", "day"])[0]["children"][0]
		self.assertNotIn("days", leaf)
		self.assertNotIn("days", stats.build_tree(facts, ["work_group"], with_days=False)[0])

	def test_flatten_rows_for_export(self):
		dims = ["work_group", "work_process"]
		rows = stats.flatten(stats.build_tree(stats.batch_facts(ROWS), dims), dims)
		self.assertEqual(rows[0]["cells"], ["织机 · A", ""])
		self.assertFalse(rows[0]["leaf"])
		self.assertEqual(rows[1]["cells"], ["织机 · A", "织片"])
		self.assertTrue(rows[1]["leaf"])

	def test_top_groups_by_owed(self):
		top = stats.top_groups(stats.batch_facts(ROWS))
		self.assertEqual([(r["work_group"], r["value"]) for r in top], [("C", 280), ("12", 100)])


class TestFlow(unittest.TestCase):
	def test_transfer_counts_as_out_for_source_group(self):
		facts = stats.flow_facts(ROWS, [rcpt("SH-1", "WF-1", "缝盘", "C", 100), rcpt("SH-2", "WF-2", "缝盘", "12", 20)])
		tree = {n["key"].split(" · ")[1]: n["totals"] for n in stats.build_tree(facts, ["work_group"], stats.MODE_FLOW)}
		self.assertEqual(tree["C"]["sent"], 500)
		self.assertEqual(tree["C"]["transferred"], 120)
		self.assertEqual(tree["C"]["received"], 100)
		self.assertEqual(tree["C"]["delta"], 280)
		self.assertEqual(tree["12"]["sent"], 120)
		self.assertEqual(tree["12"]["delta"], 100)
		self.assertEqual(tree["C"]["count"], 2)  # 转出行不算单数

	def test_day_dimension_uses_event_date(self):
		facts = stats.flow_facts(ROWS[:1], [rcpt("SH-1", "WF-1", "缝盘", "C", 100)])
		days = [n["key"] for n in stats.build_tree(facts, ["day"], stats.MODE_FLOW)]
		self.assertEqual(days, ["2026-12-04", "2026-12-03"])


class TestScopeAndFilters(unittest.TestCase):
	def test_receiver_only_sees_own_groups(self):
		facts = stats.batch_facts(ROWS)
		mine = stats.filter_facts(facts, keys={rules.factory_group_key("缝盘", "12")})
		self.assertEqual([f["ref"] for f in mine], ["WF-2"])
		self.assertEqual(stats.filter_facts(facts, keys=set()), [])
		self.assertEqual(len(stats.filter_facts(facts, keys=None)), 4)

	def test_receiver_sees_transfer_out_of_own_group(self):
		facts = stats.flow_facts(ROWS[1:2], [])
		mine = stats.filter_facts(facts, keys={rules.factory_group_key("缝盘", "C")})
		self.assertEqual([(f["kind"], f["transferred"]) for f in mine], [(stats.KIND_TRANSFER_OUT, 120)])

	def test_text_stage_process_filters(self):
		facts = stats.batch_facts(ROWS)
		self.assertEqual(len(stats.filter_facts(facts, text="s2")), 1)
		self.assertEqual(len(stats.filter_facts(facts, text="PO-S1")), 3)
		self.assertEqual(len(stats.filter_facts(facts, stages=["织机"])), 1)
		self.assertEqual(len(stats.filter_facts(facts, processes=["缝盘", "织片"])), 3)

	def test_same_group_name_in_two_stages_kept_apart(self):
		facts = stats.batch_facts([disp("X1", "织机", "A", 10, process="织片"), disp("X2", "缝盘", "A", 20)])
		self.assertEqual([n["key"] for n in stats.build_tree(facts, ["work_group"])], ["织机 · A", "缝盘 · A"])

	def test_clean_dims(self):
		self.assertEqual(stats.clean_dims([]), list(stats.DEFAULT_DIMS))
		self.assertEqual(stats.clean_dims(["style", "x", "style", "day", "month", "stage"]), ["style", "day", "month"])
		self.assertEqual(stats.clean_mode("bad"), stats.MODE_BATCH)

	def test_receiver_column_labels(self):
		self.assertIn(("owed", "还欠"), stats.columns(stats.MODE_BATCH, receiver=True))
		self.assertIn(("received", "收回"), stats.columns(stats.MODE_FLOW))


class TestPage(unittest.TestCase):
	def test_page_open_to_staff_and_receivers(self):
		data = json.loads((PAGE_DIR / "transit_stats.json").read_text(encoding="utf-8"))
		self.assertEqual(data["name"], "transit-stats")
		roles = {r["role"] for r in data["roles"]}
		self.assertTrue(set(rules.ALL_ROLES) <= roles)

	def test_endpoints_check_scope(self):
		src = (PKG / "stats.py").read_text(encoding="utf-8")
		for fn in ("def get_stats", "def get_detail", "def export_stats"):
			body = src.split(fn, 1)[1].split("\n\n\n", 1)[0]
			self.assertIn("_scope()", body, fn)
		self.assertNotIn("allow_guest", src)


if __name__ == "__main__":
	unittest.main()
