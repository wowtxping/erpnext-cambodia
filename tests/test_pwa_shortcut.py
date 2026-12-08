"""Contract tests for the installable PWA and legacy worker recovery."""
import json
import struct
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PWA_DIR = ROOT / "site" / "pwa"


class PwaAssetTests(unittest.TestCase):
    def test_manifest_opens_installed_app_at_desk(self):
        manifest = json.loads((PWA_DIR / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest.get("id"), "/app")
        self.assertEqual(manifest.get("start_url"), "/desk")
        self.assertEqual(manifest.get("scope"), "/")
        self.assertEqual(manifest.get("display"), "standalone")
        self.assertEqual(manifest.get("name"), "Knitwear ERP")
        srcs = [icon.get("src") for icon in manifest.get("icons", [])]
        self.assertEqual(srcs, ["/pwa-icon-192.png?v=2", "/pwa-icon-512.png?v=2"])

    def test_icons_exist_opaque_with_expected_dimensions(self):
        expected = {
            "pwa-icon-180.png": (180, 180),
            "pwa-icon-192.png": (192, 192),
            "pwa-icon-512.png": (512, 512),
        }
        for name, dims in expected.items():
            with self.subTest(icon=name):
                raw = (PWA_DIR / "icons" / name).read_bytes()
                self.assertTrue(raw.startswith(b"\x89PNG\r\n\x1a\n"))
                w, h, _bit_depth, color_type = struct.unpack(">IIBB", raw[16:26])
                self.assertEqual((w, h), dims)
                self.assertEqual(color_type, 2, f"{name} must be opaque RGB (no alpha)")

    def test_sw_is_a_kill_switch_only(self):
        sw = (PWA_DIR / "sw.js").read_text(encoding="utf-8")
        self.assertIn("self.registration.unregister()", sw)
        self.assertNotIn('addEventListener("fetch"', sw)
        self.assertNotIn("respondWith", sw)
        self.assertNotIn("caches.open", sw)

    def test_install_script_ships_kill_switch_and_pwa_assets(self):
        raw = (PWA_DIR / "install.sh").read_bytes()
        self.assertNotIn(b"\r\n", raw)
        text = raw.decode("utf-8")
        self.assertNotIn('rm -f "$DEST"/sw.js', text)
        self.assertIn('"$HERE/sw.js"', text)
        self.assertIn("pwa-icon-180.png", text)

    def test_injectors_do_not_register_workers_or_override_the_manifest(self):
        pwa_js = (PWA_DIR / "pwa.js").read_text(encoding="utf-8")
        snippet = (PWA_DIR / "head_html.snippet.html").read_text(encoding="utf-8")
        for label, content in [("pwa.js", pwa_js), ("head_html.snippet.html", snippet)]:
            with self.subTest(file=label):
                self.assertNotIn(".register(", content)
                self.assertNotIn("navigationPreload", content)
                self.assertNotIn("apple-mobile-web-app-capable", content)
                self.assertNotIn("mobile-web-app-capable", content)
                self.assertIn("unregister()", content)
        self.assertIn('addLink("manifest", "/manifest.json")', pwa_js)
        self.assertIn('rel="manifest"', snippet)
        self.assertIn("Knitwear ERP", pwa_js)
        self.assertIn("application-name", pwa_js)


if __name__ == "__main__":
    unittest.main()
