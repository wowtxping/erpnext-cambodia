"""Every custom app stamps its /assets includes with a content hash.

nginx serves /assets with no Cache-Control, so browsers reuse cached copies
heuristically for days. A hand-bumped ?v= is easy to forget (completion had
none at all); the content hash makes the URL change whenever the file does.
"""
import ast
import hashlib
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INCLUDE_KEYS = ("app_include_js", "app_include_css", "web_include_js", "web_include_css")


def hooks_files():
	return sorted(ROOT.glob("apps/*/*/hooks.py"))


def helper_source(tree, text):
	for node in tree.body:
		if isinstance(node, ast.FunctionDef) and node.name == "_stamp_assets":
			return ast.get_source_segment(text, node)
	return None


def run_stamp(hooks_path, urls):
	text = hooks_path.read_text(encoding="utf-8")
	src = helper_source(ast.parse(text), text)
	app = hooks_path.parent.name
	ns = {"app_name": app, "__file__": str(hooks_path)}
	exec(src, ns)
	return ns["_stamp_assets"](urls)


class AssetStampTests(unittest.TestCase):
	def test_every_include_list_is_stamped_with_one_shared_helper(self):
		helpers = set()
		checked = 0
		for hooks in hooks_files():
			text = hooks.read_text(encoding="utf-8")
			tree = ast.parse(text)
			assigned = [
				n.targets[0].id
				for n in tree.body
				if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and n.targets[0].id in INCLUDE_KEYS
			]
			for key in set(assigned):
				with self.subTest(hooks=str(hooks.relative_to(ROOT)), key=key):
					self.assertIn("%s = _stamp_assets(%s)" % (key, key), text)
					checked += 1
			if assigned:
				src = helper_source(tree, text)
				self.assertIsNotNone(src, hooks)
				helpers.add(src)
		self.assertGreaterEqual(checked, 8)
		self.assertEqual(len(helpers), 1, "keep _stamp_assets identical in every hooks.py")

	def test_stamp_appends_content_hash_and_keeps_manual_version(self):
		hooks = ROOT / "apps/completion/completion/hooks.py"
		public = hooks.parent / "public"
		js = public / "js" / "production_order_completion.js"
		digest = hashlib.sha1(js.read_bytes()).hexdigest()[:10]
		out = run_stamp(
			hooks,
			[
				"/assets/completion/js/production_order_completion.js",
				"/assets/completion/js/production_order_completion.js?v=3",
				"/assets/completion/js/missing.js?v=1",
				"/assets/frappe/js/other.js",
				"desk.bundle.js",
			],
		)
		self.assertEqual(out[0], "/assets/completion/js/production_order_completion.js?h=" + digest)
		self.assertEqual(out[1], "/assets/completion/js/production_order_completion.js?v=3&h=" + digest)
		self.assertEqual(out[2], "/assets/completion/js/missing.js?v=1")
		self.assertEqual(out[3:], ["/assets/frappe/js/other.js", "desk.bundle.js"])

	def test_every_listed_include_file_exists(self):
		for hooks in hooks_files():
			app = hooks.parent.name
			text = hooks.read_text(encoding="utf-8")
			for url in re.findall(r'"(/assets/%s/[^"?]+)' % app, text):
				with self.subTest(url=url):
					self.assertTrue((hooks.parent / "public" / url[len("/assets/%s/" % app) :]).is_file(), url)


if __name__ == "__main__":
	unittest.main()
