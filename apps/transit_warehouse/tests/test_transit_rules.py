import pathlib
import sys
import json
import unittest

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))

from transit_warehouse.domain import rules  # noqa: E402


def row(name, stage, group, qty, received, time, style="S1", process="缝盘"):
	return {
		"name": name, "stage": stage, "work_group": group, "qty": qty, "received_qty": received,
		"owed_qty": qty - received, "dispatch_time": time, "style_no": style, "production_order": "PO-" + style,
		"work_process": process,
	}


class TestGroups(unittest.TestCase):
	def test_groups_match_quality_inspection_sets(self):
		self.assertEqual(rules.group_order("织机")[:5], ["A", "S", "XY", "FX", "DFHD"])
		self.assertIn("ZCZ", rules.group_order("织机"))
		self.assertNotIn("C", rules.group_order("织机"))
		self.assertEqual([g for g in rules.group_order("后整") if g != "5"], rules.group_order("缝盘"))
		self.assertIn("C", rules.group_order("缝盘"))
		self.assertIn("YF", rules.group_order("后整"))
		self.assertNotIn("DFHD", rules.group_order("后整"))
		self.assertTrue(rules.is_valid_group("织机", "DFHD"))
		self.assertFalse(rules.is_valid_group("缝盘", "DFHD"))
		self.assertFalse(rules.is_valid_group("其它", "A"))


class TestQuantities(unittest.TestCase):
	def test_to_qty(self):
		self.assertEqual(rules.to_qty(""), 0)
		self.assertEqual(rules.to_qty("1,200"), 1200)
		self.assertEqual(rules.to_qty(12.0), 12)
		for bad in ("1.5", -1, "x", 2.5, True):
			with self.assertRaises(ValueError):
				rules.to_qty(bad)

	def test_normalize_cells(self):
		cells = rules.normalize_cells([
			{"po_no": " P1 ", "color_name": "Red", "size_code": "M", "qty": 5},
			{"po_no": "P1", "color_name": "Red", "size_code": "M", "qty": "3"},
			{"po_no": "", "color_name": "Blue", "size_code": "L", "qty": 0},
		])
		self.assertEqual(cells, {("P1", "Red", "M"): 8})
		with self.assertRaises(ValueError):
			rules.normalize_cells([{"color_name": "", "size_code": "M", "qty": 1}])

	def test_status(self):
		self.assertEqual(rules.dispatch_totals(100, []), (0, 100, "未收回"))
		self.assertEqual(rules.dispatch_totals(100, [30, 20]), (50, 50, "部分收回"))
		self.assertEqual(rules.dispatch_totals(100, [100]), (100, 0, "已收齐"))


class TestChecks(unittest.TestCase):
	def test_dispatch(self):
		self.assertEqual(rules.check_dispatch(10, {}), [])
		self.assertTrue(rules.check_dispatch(0, {}))
		self.assertTrue(rules.check_dispatch(10, {("", "R", "M"): 9}))
		self.assertTrue(rules.check_dispatch(10, {}, received=11))
		self.assertTrue(rules.check_dispatch(10, {("", "R", "M"): 10}, 5, {("", "B", "M"): 5}))

	def test_receipt_cannot_exceed_owed(self):
		self.assertEqual(rules.check_receipt(100, {}, 40, {}, 60, {}), [])
		self.assertTrue(rules.check_receipt(100, {}, 40, {}, 61, {}))
		self.assertTrue(rules.check_receipt(100, {}, 0, {}, 0, {}))

	def test_receipt_cells(self):
		sent = {("P1", "R", "M"): 6, ("P1", "R", "L"): 4}
		self.assertEqual(rules.check_receipt(10, sent, 2, {("P1", "R", "M"): 2}, 4, {("P1", "R", "M"): 4}), [])
		self.assertTrue(rules.check_receipt(10, sent, 2, {("P1", "R", "M"): 2}, 5, {("P1", "R", "M"): 5}))
		self.assertTrue(rules.check_receipt(10, sent, 0, {}, 3, {("P1", "B", "M"): 3}))
		self.assertTrue(rules.check_receipt(10, {}, 0, {}, 3, {("P1", "R", "M"): 3}))
		self.assertTrue(rules.check_receipt(10, sent, 0, {}, 4, {("P1", "R", "M"): 3}))


class TestBoard(unittest.TestCase):
	def setUp(self):
		self.rows = [
			row("WF1", "缝盘", "C", 100, 40, "2026-12-01 09:00:00"),
			row("WF2", "缝盘", "A", 50, 0, "2026-12-03 09:00:00", style="S2"),
			row("WF3", "缝盘", "C", 30, 30, "2026-12-02 09:00:00"),
			row("WF4", "织机", "DFHD", 20, 5, "2026-12-02 10:00:00", process="织片"),
			row("WF5", "缝盘", "A", 10, 0, "2026-12-04 09:00:00"),
		]

	def test_areas_groups_and_sort(self):
		areas = rules.build_board(self.rows)
		self.assertEqual([a["stage"] for a in areas], ["织机", "缝盘", "后整"])
		link = areas[1]
		self.assertEqual([g["work_group"] for g in link["groups"]], ["A", "C"])  # picker order, not alphabetic
		self.assertEqual([c["name"] for c in link["groups"][0]["cards"]], ["WF5", "WF2"])  # newest first
		self.assertEqual(link["groups"][1]["owed_qty"], 60)
		self.assertEqual(link["count"], 3)  # WF3 fully received is hidden by default
		self.assertEqual(areas[2]["groups"], [])

	def test_filters(self):
		areas = rules.build_board(self.rows, {"status": "all"}, "asc")
		self.assertEqual([c["name"] for c in areas[1]["groups"][1]["cards"]], ["WF1", "WF3"])
		done = rules.build_board(self.rows, {"status": "done"})
		self.assertEqual(done[1]["count"], 1)
		only = rules.build_board(self.rows, {"style": "s2", "work_groups": ["A"]})
		self.assertEqual(only[1]["count"], 1)
		dated = rules.build_board(self.rows, {"status": "all", "from_date": "2026-12-02", "to_date": "2026-12-03"})
		self.assertEqual(dated[1]["count"], 2)
		proc = rules.build_board(self.rows, {"processes": ["织片"]})
		self.assertEqual((proc[0]["count"], proc[1]["count"]), (1, 0))


class TestShipment(unittest.TestCase):
	def test_signature(self):
		import base64
		png = rules.PNG_MAGIC + b"\0" * 400
		good = rules.SIGNATURE_PREFIX + base64.b64encode(png).decode()
		self.assertEqual(rules.check_signature(good), good)
		for bad in (None, "", "data:image/jpeg;base64,AAAA", rules.SIGNATURE_PREFIX + "!!!",
				rules.SIGNATURE_PREFIX + base64.b64encode(b"GIF89a" + b"\0" * 400).decode(),
				rules.SIGNATURE_PREFIX + base64.b64encode(rules.PNG_MAGIC).decode(),
				rules.SIGNATURE_PREFIX + "A" * (rules.MAX_SIGNATURE_BYTES * 2)):
			with self.assertRaises(ValueError):
				rules.check_signature(bad)

	def test_shipment_lines(self):
		errors, clean = rules.shipment_lines([
			{"production_order": "PO1", "process": "缝盘", "qty": "10"},
			{"production_order": "", "process": "", "qty": ""},
			{"production_order": "PO2", "work_process": "上领", "qty": 5},
		])
		self.assertEqual(errors, [])
		self.assertEqual([c["qty"] for c in clean], [10, 5])
		self.assertEqual(clean[1]["work_process"], "上领")
		self.assertTrue(rules.shipment_lines([{"production_order": "PO1", "process": "", "qty": 1}])[0])
		self.assertTrue(rules.shipment_lines([{"production_order": "PO1", "process": "x", "qty": 0}])[0])
		self.assertEqual(rules.shipment_lines([])[0], ["请至少填写一行"])

	def test_shipment_color_lines(self):
		# 添加行：同一款分颜色，外发数量 = 各行件数合计（忽略填的 qty）
		errors, clean = rules.shipment_lines([{"production_order": "PO1", "process": "缝盘", "qty": "5", "colors": [
			{"color_name": " 红 ", "package_count": "2", "qty": "120"}, {"color_name": "", "qty": ""}, {"color_name": "蓝", "qty": 60},
		]}])
		self.assertEqual(errors, [])
		self.assertEqual(clean[0]["qty"], 180)
		self.assertEqual(clean[0]["color_summary"], "红 2包 120件；蓝 60件")
		self.assertEqual(json.loads(clean[0]["color_lines"])[1], {"color_name": "蓝", "package_count": 0, "qty": 60})
		errors, _ = rules.shipment_lines([{"production_order": "PO1", "process": "缝盘", "colors": [{"color_name": "", "qty": 3}]}])
		self.assertIn("请填颜色", errors[0])
		errors, _ = rules.shipment_lines([{"production_order": "PO1", "process": "缝盘", "colors": [{"color_name": "红", "qty": 0, "package_count": 1}]}])
		self.assertIn("请填件数", errors[0])
		_, clean = rules.shipment_lines([{"production_order": "PO1", "process": "缝盘", "qty": 7}])
		self.assertEqual((clean[0]["qty"], clean[0]["color_lines"]), (7, None))

	def test_color_receipt(self):
		sent = {"红": 120, "蓝": 60}
		self.assertEqual(rules.check_color_receipt(sent, {"红": 100}, {"红": 20, "蓝": 10}, 30), [])
		self.assertIn("只欠 20", rules.check_color_receipt(sent, {"红": 100}, {"红": 21}, 21)[0])
		self.assertIn("请按颜色", rules.check_color_receipt(sent, {}, {}, 10)[0])
		self.assertIn("没有颜色", rules.check_color_receipt(sent, {}, {"黑": 1}, 1)[0])
		self.assertIn("不一致", rules.check_color_receipt(sent, {}, {"红": 5}, 6)[0])
		self.assertIn("没有分颜色", rules.check_color_receipt({}, {}, {"红": 5}, 5)[0])
		self.assertEqual(rules.check_color_receipt({}, {}, {}, 5), [])
		self.assertEqual(rules.color_totals([{"color_name": "红", "qty": 1}, {"color_name": " 红", "qty": 2}]), {"红": 3})


class TestFactoryRules(unittest.TestCase):
	def test_groups(self):
		errors, clean = rules.check_factory_groups([
			{"stage": "缝盘", "work_group": " C "}, {"stage": "后整", "work_group": "C"}, {"stage": "", "work_group": ""},
		])
		self.assertEqual(errors, [])
		self.assertEqual(clean, [{"stage": "缝盘", "work_group": "C"}, {"stage": "后整", "work_group": "C"}])
		errors, _ = rules.check_factory_groups([{"stage": "缝盘", "work_group": "C"}, {"stage": "缝盘", "work_group": "C"}])
		self.assertIn("重复", errors[0])
		errors, _ = rules.check_factory_groups([{"stage": "织机", "work_group": "C"}])  # C 不是织机组别
		self.assertEqual(len(errors), 1)
		errors, _ = rules.check_factory_groups([{"stage": "缝盘", "work_group": "C"}], {rules.factory_group_key("缝盘", "C"): "一分厂"})
		self.assertIn("一分厂", errors[0])

	def test_can_sign(self):
		mine = [rules.factory_group_key("缝盘", "C")]
		self.assertEqual(rules.can_factory_sign(rules.SHIP_IN_TRANSIT, rules.factory_group_key("缝盘", "C"), mine), "")
		self.assertIn("不是发给", rules.can_factory_sign(rules.SHIP_IN_TRANSIT, rules.factory_group_key("缝盘", "12"), mine))
		self.assertIn("不是发给", rules.can_factory_sign(rules.SHIP_IN_TRANSIT, rules.factory_group_key("后整", "C"), mine))
		self.assertIn("已经签收", rules.can_factory_sign(rules.SHIP_SIGNED, mine[0], mine))
		self.assertIn("已取消", rules.can_factory_sign(rules.SHIP_CANCELLED, mine[0], mine))
		self.assertIn("还没有", rules.can_factory_sign(rules.SHIP_DRAFT, mine[0], mine))
		self.assertIn("不是发给", rules.can_factory_sign(rules.SHIP_IN_TRANSIT, mine[0], []))


class TestSignatureSize(unittest.TestCase):
	def test_crop_and_fit(self):
		# 手机 3 倍屏原图 1086×815，墨迹在中间
		box, size = rules.signature_box(1086, 815, (100, 300, 1000, 600))
		self.assertEqual(box, (88, 288, 1012, 612))
		self.assertLessEqual(size[0], rules.SIGNATURE_MAX_W)
		self.assertLessEqual(size[1], rules.SIGNATURE_MAX_H)
		self.assertEqual(size[0], 480)

	def test_tall_and_small(self):
		_, size = rules.signature_box(400, 900, (10, 10, 390, 890))
		self.assertEqual(size[1], 240)
		self.assertLessEqual(size[0], 480)
		box, size = rules.signature_box(120, 90, None)  # 小图不放大
		self.assertEqual((box, size), ((0, 0, 120, 90), (120, 90)))


class TestPeriod(unittest.TestCase):
	def test_ranges(self):
		from datetime import date
		thu = date(2026, 12, 3)
		self.assertEqual(rules.period_range("today", thu), (thu, thu))
		self.assertEqual(rules.period_range("week", thu), (date(2026, 11, 30), date(2026, 12, 6)))  # 周一到周日
		self.assertEqual(rules.period_range("month", thu), (date(2026, 12, 1), date(2026, 12, 31)))
		self.assertEqual(rules.period_range("month", date(2027, 2, 14)), (date(2027, 2, 1), date(2027, 2, 28)))
		self.assertEqual(rules.period_range("week", date(2026, 11, 30)), (date(2026, 11, 30), date(2026, 12, 6)))
		self.assertEqual(rules.period_range("", thu), (None, None))

	def test_board_totals_follow_range(self):
		rows = [
			{"name": "a", "stage": "缝盘", "work_group": "C", "qty": 100, "received_qty": 40, "owed_qty": 60, "dispatch_time": "2026-12-03 09:00:00"},
			{"name": "b", "stage": "缝盘", "work_group": "C", "qty": 50, "received_qty": 0, "owed_qty": 50, "dispatch_time": "2026-11-20 09:00:00"},
		]
		today = rules.build_board(rows, {"status": "all", "from_date": "2026-12-03", "to_date": "2026-12-03"})
		link = [a for a in today if a["stage"] == "缝盘"][0]
		self.assertEqual((link["count"], link["qty"], link["owed_qty"]), (1, 100, 60))
		self.assertEqual(link["groups"][0]["qty"], 100)
		month = rules.build_board(rows, {"status": "all", "from_date": "2026-11-01", "to_date": "2026-11-30"})
		self.assertEqual([a for a in month if a["stage"] == "缝盘"][0]["qty"], 50)


class TestPieceArrival(unittest.TestCase):
	def test_normalize(self):
		rows = rules.normalize_piece_lines([
			{"work_group": "jtl", "piece_type": "织片", "color_name": " 黑色 ", "qty": "120"},
			{"work_group": "CN", "piece_type": "成衣", "color_name": "", "qty": 30},
			{"work_group": "", "piece_type": "", "color_name": "", "qty": ""},
			{"work_group": "JTL", "piece_type": "织片", "color_name": "黑色", "qty": 5},
		])
		self.assertEqual(rows, [
			{"work_group": "JTL", "piece_type": "织片", "color_name": "黑色", "qty": 125},
			{"work_group": "CN", "piece_type": "成衣", "color_name": "", "qty": 30},
		])

	def test_errors(self):
		for lines, msg in (
			([], "至少"),
			([{"work_group": "XX", "piece_type": "织片", "qty": 1}], "组别"),
			([{"work_group": "CN", "piece_type": "", "qty": 1}], "类型"),
			([{"work_group": "CN", "piece_type": "织片", "color_name": "红", "qty": ""}], "大于 0"),
			([{"work_group": "CN", "piece_type": "织片", "qty": "1.5"}], "整数"),
		):
			with self.assertRaises(ValueError) as ctx:
				rules.normalize_piece_lines(lines)
			self.assertIn(msg, str(ctx.exception))


if __name__ == "__main__":
	unittest.main()


class TestShipmentMeta(unittest.TestCase):
	def test_optional_count(self):
		self.assertEqual(rules.optional_count(""), 0)
		self.assertEqual(rules.optional_count(None), 0)
		self.assertEqual(rules.optional_count("12"), 12)
		self.assertEqual(rules.optional_count(7), 7)
		for bad in ("-1", "abc", "1.5", "10000"):
			with self.assertRaises(ValueError):
				rules.optional_count(bad)

	def test_clean_plate(self):
		self.assertEqual(rules.clean_plate("  3a   1234 "), "3A 1234")
		self.assertEqual(rules.clean_plate(None), "")
		self.assertEqual(len(rules.clean_plate("x" * 50)), 20)

	def test_gray_levels(self):
		self.assertEqual(len(rules.SIGNATURE_GRAY_LEVELS), 256)
		self.assertEqual(sorted(set(rules.SIGNATURE_GRAY_LEVELS)), [0, 85, 170, 255])


class TestGroupTransfer(unittest.TestCase):
	SRC = {"name": "WF-1", "stage": "缝盘", "work_group": "C", "sign_status": "已签收", "owed_qty": 60, "has_cells": False}
	KEYS = ["缝盘|C"]

	def test_owed_excludes_transferred(self):
		self.assertEqual(rules.dispatch_totals(100, [], 40), (0, 60, "未收回"))
		self.assertEqual(rules.dispatch_totals(100, [30], 40), (30, 30, "部分收回"))
		self.assertEqual(rules.dispatch_totals(100, [60], 40), (60, 0, "已收齐"))
		self.assertEqual(rules.dispatch_totals(100, [], 100), (0, 0, "已全部转出"))

	def test_dispatch_cannot_shrink_below_received_plus_transferred(self):
		self.assertEqual(rules.check_dispatch(100, {}, 50, None, 50), [])
		self.assertTrue(rules.check_dispatch(100, {}, 51, None, 50))

	def test_transfer_lines(self):
		errors, clean = rules.transfer_lines([{"dispatch": "WF-1", "qty": "10"}, {"dispatch": "WF-1", "qty": 5},
			{"dispatch": "WF-2", "qty": ""}, {"dispatch": "", "qty": 3}])
		self.assertEqual((errors, clean), ([], {"WF-1": 15}))
		self.assertTrue(rules.transfer_lines([])[0])
		self.assertTrue(rules.transfer_lines([{"dispatch": "WF-1", "qty": "1.5"}])[0])

	def test_check_transfer(self):
		self.assertEqual(rules.check_transfer(self.SRC, 60, self.KEYS, "12"), [])
		self.assertTrue(rules.check_transfer(self.SRC, 61, self.KEYS, "12"))  # more than owed
		self.assertTrue(rules.check_transfer(self.SRC, 10, ["缝盘|12"], "12"))  # not my group
		self.assertTrue(rules.check_transfer(dict(self.SRC, sign_status="在途"), 10, self.KEYS, "12"))
		self.assertTrue(rules.check_transfer(dict(self.SRC, has_cells=True), 10, self.KEYS, "12"))
		self.assertTrue(rules.check_transfer(self.SRC, 10, self.KEYS, "C"))  # to itself

	def test_board_counts_transfer_once(self):
		rows = [
			{"name": "WF-1", "stage": "缝盘", "work_group": "C", "qty": 100, "transferred_qty": 40, "received_qty": 20,
				"owed_qty": 40, "dispatch_time": "2026-12-04 08:00:00"},
			{"name": "WF-2", "stage": "缝盘", "work_group": "12", "qty": 40, "transferred_qty": 0, "received_qty": 10,
				"owed_qty": 30, "dispatch_time": "2026-12-04 09:00:00", "source_dispatch": "WF-1", "from_group": "C"},
		]
		area = rules.build_board(rows, {"status": "all"})[1]
		self.assertEqual((area["qty"], area["received_qty"], area["owed_qty"]), (100, 30, 70))
		self.assertEqual(area["qty"], area["received_qty"] + area["owed_qty"])

	def test_photos(self):
		self.assertEqual(rules.clean_photos(["/private/files/a.jpg", "", "/files/b.jpg"]), ["/private/files/a.jpg", "/files/b.jpg"])
		self.assertEqual(rules.clean_photos(None), [])
		with self.assertRaises(ValueError):
			rules.clean_photos(["/files/a.jpg", "/files/b.jpg", "/files/c.jpg"])
		for bad in ("https://evil.example/x.jpg", "/files/../x", "javascript:alert(1)"):
			with self.assertRaises(ValueError):
				rules.clean_photo_url(bad)


class TestFinishingProcesses(unittest.TestCase):
	def test_list(self):
		self.assertEqual(len(rules.FINISHING_PROCESSES), 12)
		self.assertEqual(len(set(rules.FINISHING_PROCESSES)), 12)
		self.assertEqual(rules.FINISHING_PROCESSES[-1], "挑拉链")
		fin = [n for n, s in rules.DEFAULT_PROCESSES if s == rules.STAGE_FINISHING]
		self.assertEqual(tuple(fin), rules.FINISHING_PROCESSES)


class TestLinkingProcesses(unittest.TestCase):
	def test_list(self):
		lk = [n for n, s in rules.DEFAULT_PROCESSES if s == rules.STAGE_LINKING]
		self.assertEqual(tuple(lk), rules.LINKING_PROCESSES)
		self.assertEqual(len(set(rules.LINKING_PROCESSES)), len(rules.LINKING_PROCESSES))
		for name in ("缝盘", "上袖埋夹", "埋夹", "上领", "挑撞", "挑嘴", "补衣", "缝挑", "织缝挑", "织片连吓栏"):
			self.assertIn(name, rules.LINKING_PROCESSES)
		names = [n for n, _ in rules.DEFAULT_PROCESSES]
		self.assertEqual(len(set(names)), len(names))
		self.assertTrue(all("." not in n for n in names))


def test_finishing_has_group_5_linking_does_not():
	assert rules.is_valid_group("后整", "5")
	assert not rules.is_valid_group("缝盘", "5")
	assert not rules.is_valid_group("织机", "5")
	assert rules.is_valid_group("缝盘", "C") and rules.is_valid_group("后整", "C")
	assert set(rules.group_order("缝盘")) | {"5"} == set(rules.group_order("后整"))
