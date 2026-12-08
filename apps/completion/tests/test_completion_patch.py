import pathlib
import sys
import types
import unittest
from unittest import mock

APP_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
	sys.path.insert(0, str(APP_ROOT))

fake_frappe = types.ModuleType("frappe")
setattr(fake_frappe, "db", mock.Mock())
sys.modules.setdefault("frappe", fake_frappe)

from completion.patches.v1_0.swap_pressing_mending import normalize_order_rows  # noqa: E402


def row(name, department, order, idx, status="待前序"):
	return {
		"name": name,
		"department": department,
		"department_order": order,
		"idx": idx,
		"stage_status": status,
	}


class TestCompletionPatch(unittest.TestCase):
	def setUp(self):
		fake_frappe.db.reset_mock()

	def test_old_order_is_normalized_and_idempotent(self):
		old_rows = [row("s6", "查补", 6, 6), row("s7", "烫衣", 7, 7)]
		self.assertTrue(normalize_order_rows(old_rows))
		updates = {
			call.args[1]: call.args[2]
			for call in fake_frappe.db.set_value.call_args_list
		}
		self.assertEqual(updates["s6"], {"department_order": 7, "idx": 7})
		self.assertEqual(updates["s7"], {"department_order": 6, "idx": 6})

		new_rows = [row("s6", "查补", 7, 7), row("s7", "烫衣", 6, 6)]
		fake_frappe.db.reset_mock()
		self.assertFalse(normalize_order_rows(new_rows))
		fake_frappe.db.set_value.assert_not_called()

	def test_new_order_is_not_reversed(self):
		self.assertFalse(normalize_order_rows([row("s6", "烫衣", 6, 6), row("s7", "查补", 7, 7)]))
		fake_frappe.db.set_value.assert_not_called()

	def test_signed_or_changed_order_is_left_alone(self):
		self.assertFalse(
			normalize_order_rows(
				[row("s6", "查补", 6, 6, "已完工"), row("s7", "烫衣", 7, 7)]
			)
		)
		self.assertFalse(
			normalize_order_rows([row("s6", "查补", 6, 6), row("s7", "烫衣", 7, 7, "已跳过")])
		)
		fake_frappe.db.set_value.assert_not_called()


if __name__ == "__main__":
	unittest.main()
