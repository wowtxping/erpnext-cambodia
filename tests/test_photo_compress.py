"""Shared photo compression: copies in sync, hooks load it, algorithm behaves.

The algorithm test runs scripts/shared_js/photo_compress.js in node against a
fake canvas whose JPEG size follows a power law of the long side.
"""

import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 100 * 1024
APPS = {
	"knitwear_qc": "apps/knitwear_qc/knitwear_qc",
	"knitwear_piece_rate": "apps/knitwear_piece_rate/knitwear_piece_rate",
	"accessories_management": "apps/accessories_management/accessories_management",
	"yarn_management": "apps/yarn_management/yarn_management",
	"transit_warehouse": "apps/transit_warehouse/transit_warehouse",
}
CAMERA_JS = ROOT / "scripts/shared_js/photo_camera.js"


def _defect_camera_script():
	data = json.loads((ROOT / "fixtures/customisations.json").read_text(encoding="utf-8"))
	return next(c["script"] for c in data["Client Script"] if c["name"] == "QC Defect Log: camera")


class SharedCopiesTest(unittest.TestCase):
	def test_app_copies_match_canonical(self):
		result = subprocess.run(
			[sys.executable, str(ROOT / "scripts/sync_shared_js.py"), "--check"], capture_output=True, text=True
		)
		self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

	def test_each_app_loads_it_on_every_desk_page(self):
		for app, pkg in APPS.items():
			hooks = (ROOT / pkg / "hooks.py").read_text(encoding="utf-8")
			# one shared URL for every app (hooks._shared_js), so the browser downloads it once
			self.assertRegex(hooks, r'_shared_js\("photo_compress\.js\?v=\d+"\)', app)

	def test_brand_free_apps_copy_has_no_brand(self):
		text = (ROOT / "scripts/shared_js/photo_compress.js").read_text(encoding="utf-8").lower()
		self.assertNotIn("knitwear_", text)

class CameraUiTest(unittest.TestCase):
	def _check(self, script, prefix):
		for bid, label in (("snap", "拍照"), ("retake", "重拍"), ("done", "完成")):
			m = re.search(r"<button[^\n]*id=\"%s-%s\"[^\n]*\n[^\n]*<svg" % (prefix, bid), script)
			self.assertIsNotNone(m, "%s-%s should be an icon button" % (prefix, bid))
			self.assertIn('aria-label="\' + t("%s")' % label, m.group(0))
		snap = script.split('"#%s-snap"' % prefix, 1)[1].split('"#%s-retake"' % prefix, 1)[0]
		# preview shows the captured frame before compression finishes
		self.assertLess(snap.index(".prepend("), snap.index("pendingBlob ="))
		self.assertIn("pendingBlob", script.split('"#%s-done"' % prefix, 1)[1][:600])

	def test_shared_camera(self):
		self._check(CAMERA_JS.read_text(encoding="utf-8"), "erp-cam")


@unittest.skipUnless(shutil.which("node"), "node not installed")
class AlgorithmTest(unittest.TestCase):
	@classmethod
	def setUpClass(cls):
		out = subprocess.run(
			["node", str(ROOT / "tests/photo_compress_node.cjs")], capture_output=True, text=True, check=True
		).stdout
		cls.results = {r["name"]: r for r in json.loads(out)}

	def test_typical_photos_fit_in_few_encodes_and_use_the_budget(self):
		for name in ("knit_fine", "knit_mid", "smooth"):
			r = self.results[name]
			self.assertTrue(r["ok"], r)
			self.assertLessEqual(r["size"], MAX_BYTES, r)
			self.assertLessEqual(r["encodes"], 3, r)
			self.assertGreaterEqual(r["size"], 0.7 * MAX_BYTES, r)

	def test_small_images_keep_full_size(self):
		self.assertEqual(self.results["already_small"]["side"], 1280)
		self.assertEqual(self.results["tiny_source"]["encodes"], 1)

	def test_very_detailed_still_fits(self):
		r = self.results["very_detailed"]
		self.assertTrue(r["ok"], r)
		self.assertLessEqual(r["size"], MAX_BYTES)

	def test_impossible_rejects_with_message_and_bounded_work(self):
		r = self.results["impossible"]
		self.assertFalse(r["ok"])
		self.assertIn("100 KB", r["error"])
		self.assertLessEqual(r["encodes"], 10)

	def test_source_released_once(self):
		for r in self.results.values():
			self.assertEqual(r["sourceDone"], 1, r)


if __name__ == "__main__":
	unittest.main()
