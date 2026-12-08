#!/usr/bin/env python3
"""Copy shared helpers from scripts/shared_js/ and scripts/shared_py/ into each app.

The custom apps are installed independently, so a helper used by several of
them ships as an identical copy in each app (public/js for JS, the package
root for Python). Edit the canonical file under scripts/shared_js/ or
scripts/shared_py/, then run this script.

	python3 scripts/sync_shared_js.py          # write copies
	python3 scripts/sync_shared_js.py --check  # exit 1 if any copy differs
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"

SIGNATURE_APPS = (
	"knitwear_qc",
	"knitwear_piece_rate",
	"accessories_management",
	"yarn_management",
	"transit_warehouse",
	"completion",
	"knitwear_shipping",
)

PHOTO_APPS = (
	"knitwear_qc",
	"knitwear_piece_rate",
	"accessories_management",
	"yarn_management",
	"transit_warehouse",
)

TARGETS = {
	"shared_js/photo_compress.js": [
		"apps/knitwear_qc/knitwear_qc/public/js/photo_compress.js",
		"apps/knitwear_piece_rate/knitwear_piece_rate/public/js/photo_compress.js",
		"apps/accessories_management/accessories_management/public/js/photo_compress.js",
		"apps/yarn_management/yarn_management/public/js/photo_compress.js",
		"apps/transit_warehouse/transit_warehouse/public/js/photo_compress.js",
	],
	"shared_js/photo_camera.js": [
		"apps/knitwear_qc/knitwear_qc/public/js/photo_camera.js",
		"apps/knitwear_piece_rate/knitwear_piece_rate/public/js/photo_camera.js",
		"apps/accessories_management/accessories_management/public/js/photo_camera.js",
		"apps/yarn_management/yarn_management/public/js/photo_camera.js",
		"apps/transit_warehouse/transit_warehouse/public/js/photo_camera.js",
	],
	"shared_js/signature_compact.js": ["apps/%s/%s/public/js/signature_compact.js" % (a, a) for a in SIGNATURE_APPS],
	"shared_py/signature_store.py": ["apps/%s/%s/signature_store.py" % (a, a) for a in SIGNATURE_APPS],
	"shared_py/photo_store.py": ["apps/%s/%s/photo_store.py" % (a, a) for a in PHOTO_APPS],
}


def main(check: bool) -> int:
	stale = []
	for name, targets in TARGETS.items():
		source = (SCRIPTS / name).read_text(encoding="utf-8")
		for rel in targets:
			path = ROOT / rel
			current = path.read_text(encoding="utf-8") if path.exists() else None
			if current == source:
				continue
			stale.append(rel)
			if not check:
				path.parent.mkdir(parents=True, exist_ok=True)
				path.write_text(source, encoding="utf-8")
	if check and stale:
		print("Out of date (run scripts/sync_shared_js.py):\n  " + "\n  ".join(stale))
		return 1
	for rel in stale:
		print("updated", rel)
	return 0


if __name__ == "__main__":
	sys.exit(main("--check" in sys.argv[1:]))
