#!/usr/bin/env python3
"""Generate the fixed worker-page QR code (PNG + SVG).

Build-time helper only. The app itself has no QR dependency.

    python3 scripts/generate_qr.py \
      --url https://erp.example.com/grievance \
      --svg artifacts/grievance-qr.svg \
      --png artifacts/grievance-qr.png
"""

from __future__ import annotations

import argparse
from pathlib import Path

import segno


def main() -> None:
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument("--url", required=True, help="Exact public URL encoded in the QR")
	parser.add_argument("--svg", required=True, help="Output SVG path")
	parser.add_argument("--png", required=True, help="Output PNG path")
	parser.add_argument("--scale", type=int, default=48, help="PNG pixels per module")
	parser.add_argument("--border", type=int, default=4, help="Quiet-zone modules")
	args = parser.parse_args()

	qr = segno.make(args.url, error="q", micro=False)
	for target in (args.svg, args.png):
		Path(target).parent.mkdir(parents=True, exist_ok=True)

	qr.save(
		args.svg,
		scale=10,
		border=args.border,
		dark="#000000",
		light="#ffffff",
		xmldecl=True,
		omitsize=False,
	)
	qr.save(
		args.png,
		scale=args.scale,
		border=args.border,
		dark="#000000",
		light="#ffffff",
		dpi=300,
	)
	width, height = qr.symbol_size(scale=args.scale, border=args.border)
	print(f"encoded: {args.url}")
	print(f"version: {qr.version}  error: {qr.error}  modules: {qr.symbol_size()[0]}")
	print(f"png: {args.png} ({width}x{height} px)")
	print(f"svg: {args.svg}")


if __name__ == "__main__":
	main()
