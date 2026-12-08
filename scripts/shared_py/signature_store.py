"""Touch signatures: compact the image and store it inside the same save request.

Shared copy: edit scripts/shared_py/signature_store.py, then run
scripts/sync_shared_js.py (each app ships an identical copy because the apps
install independently; tests/test_signature_store.py checks they match).

The phone sends the signature as a small PNG data URL together with the
submit/sign request (no separate /api/method/upload_file round trip).
``store_inline_signatures`` runs as a ``before_validate`` doc event:

* Attach / Attach Image fields whose name contains "signature" and whose value
  is a data URL are cropped to the ink, fitted into 480×240, reduced to 4 gray
  levels and saved as a 2-bit PNG File (usually 2–4 KB); the field then holds
  the file URL, exactly like before.
* Signature fields (stored as data URL text) are compacted the same way when
  they change.

Signature images and photos are **private** files (/private/files/…).
A private File can only be opened by its uploader until it is attached to a
document; after that, anyone who can read the document can open it.
Frappe attaches the parent's Attach fields on save by itself, but not files in
child-table rows or in text fields. ``attach_private_files`` (on_update /
on_update_after_submit doc event) attaches every private file this user
uploaded that the document refers to, in the parent or any child row.

``log_timing`` receives the phone's step timings (compress / request / render)
and writes them to the site's signature_timing log.
"""

import base64
import binascii
import io
import json
import logging
import re
import time

import frappe
from frappe import _

MAX_W = 480
MAX_H = 240
PAD = 12
MAX_INPUT_BYTES = 600 * 1024
MAX_PIXELS = 4096 * 4096
PNG_PREFIX = "data:image/png;base64,"
DATA_URL_PREFIXES = (PNG_PREFIX, "data:image/jpeg;base64,", "data:image/webp;base64,")
FILE_FIELDTYPES = ("Attach", "Attach Image")
INLINE_FIELDTYPES = ("Signature",)
# fields that may hold a /private/files/ URL (a single URL, or several inside JSON / text)
URL_FIELDTYPES = ("Attach", "Attach Image", "Data", "Small Text", "Text", "Long Text", "Code", "JSON")
PRIVATE_URL_RE = re.compile(r"/private/files/[^\s\"'<>,\]\)]+")
# 0–255 gray → 4 levels (black / dark / light / white); keeps a little anti-aliasing
GRAY_LEVELS = [min(3, v // 64) * 85 for v in range(256)]
TIMING_KEYS = ("app", "flow", "doctype", "compress_ms", "request_ms", "render_ms", "total_ms", "bytes", "width", "height", "ok")


def is_data_url(value):
	return isinstance(value, str) and value.startswith(DATA_URL_PREFIXES)


def decode_data_url(value):
	"""Bytes of an image data URL; ValueError when it is not one or is too big."""
	if not is_data_url(value):
		raise ValueError("not an image data URL")
	encoded = value.split(",", 1)[1]
	if len(encoded) > MAX_INPUT_BYTES * 4 // 3 + 4:
		raise ValueError("signature image too large")
	try:
		return base64.b64decode(encoded, validate=True)
	except (binascii.Error, ValueError) as exc:
		raise ValueError("bad base64") from exc


def fit_box(width, height, bbox, max_w=MAX_W, max_h=MAX_H, pad=PAD):
	"""Crop box around the ink (bbox or None) plus padding, and the output size fitting max_w×max_h (never upscales)."""
	if bbox:
		left, top, right, bottom = bbox
		box = (max(0, left - pad), max(0, top - pad), min(width, right + pad), min(height, bottom + pad))
	else:
		box = (0, 0, width, height)
	w, h = max(1, box[2] - box[0]), max(1, box[3] - box[1])
	scale = min(1.0, max_w / float(w), max_h / float(h))
	return box, (max(1, int(round(w * scale))), max(1, int(round(h * scale))))


def compact_png(raw):
	"""Any signature image bytes → cropped, ≤480×240, 4-level gray, 2-bit PNG bytes."""
	from PIL import Image, ImageOps

	try:
		with Image.open(io.BytesIO(raw)) as img:
			if img.width * img.height > MAX_PIXELS:
				raise ValueError("signature image too large")
			img.load()
			if img.mode in ("RGBA", "LA", "P", "PA"):
				img = img.convert("RGBA")
				bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
				bg.alpha_composite(img)
				img = bg
			gray = img.convert("L")
	except (OSError, Image.DecompressionBombError) as exc:
		raise ValueError("not an image") from exc
	ink = ImageOps.invert(gray).point(lambda v: 255 if v > 40 else 0)
	box, size = fit_box(gray.width, gray.height, ink.getbbox())
	out = gray.crop(box)
	if out.size != size:
		out = out.resize(size, Image.LANCZOS)
	out = out.point(GRAY_LEVELS).quantize(colors=4, dither=Image.Dither.NONE)
	buf = io.BytesIO()
	out.save(buf, format="PNG", optimize=True, bits=2)
	return buf.getvalue()


def compact_data_url(value):
	"""Image data URL → compact PNG data URL (keeps the original if that is already smaller)."""
	compact = PNG_PREFIX + base64.b64encode(compact_png(decode_data_url(value))).decode("ascii")
	return compact if len(compact) < len(value) else value


def _slug(text):
	return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")[:40] or "doc"


def save_signature_file(value, hint="signature", attach_to=None):
	"""Save a signature data URL as a compact private PNG File and return its file_url.

	attach_to = (doctype, name[, fieldname]) of a document that already exists; otherwise the
	file is attached by ``attach_private_files`` when the document is saved. If the request
	fails later, Frappe deletes the written file on rollback (File.on_rollback).
	"""
	raw = compact_png(decode_data_url(value))
	file_doc = frappe.get_doc(
		{
			"doctype": "File",
			"file_name": "%s-%s.png" % (_slug(hint), frappe.generate_hash(length=10)),
			"content": raw,
			"is_private": 1,
			"folder": "Home",
		}
	)
	file_doc.insert(ignore_permissions=True)
	if attach_to:
		_attach(file_doc.name, *attach_to)
	return file_doc.file_url


def _attach(file_name, doctype, name, fieldname=None):
	# quiet attach (no "Attachment" comment), the same way Frappe's attach_files_to_document does
	frappe.db.set_value(
		"File",
		file_name,
		{"attached_to_doctype": doctype, "attached_to_name": name, "attached_to_field": fieldname},
		update_modified=False,
	)


def private_urls(value):
	"""Every /private/files/… URL inside a field value (plain URL, JSON list, text)."""
	if not isinstance(value, str) or "/private/files/" not in value:
		return []
	text = value.strip()
	if text.startswith("/private/files/") and not any(c in text for c in "\"'\n<>[]"):
		urls = [text]  # a plain Attach value (the file name may contain spaces)
	else:
		urls = PRIVATE_URL_RE.findall(value)
	return [url.split("?", 1)[0] for url in urls]


def attach_private_files(doc, method=None):
	"""on_update / on_update_after_submit: attach the private files this document refers to.

	Only files the current user uploaded and that are not attached anywhere yet are taken
	(same rule as Frappe's own attach_files_to_document), so nobody can borrow someone
	else's private file by pasting its URL.
	"""
	if frappe.session.user == "Guest":
		return
	wanted = {}
	for row in [doc, *doc.get_all_children()]:
		for df in row.meta.fields:
			if df.fieldtype not in URL_FIELDTYPES:
				continue
			for url in private_urls(row.get(df.fieldname)):
				wanted.setdefault(url, df.fieldname if row is doc else None)
	delete_unused_photos(doc, wanted)
	if not wanted:
		return
	for f in frappe.get_all(
		"File",
		filters={
			"file_url": ["in", list(wanted)],
			"is_private": 1,
			"attached_to_name": ["is", "not set"],
			"owner": frappe.session.user,
		},
		fields=["name", "file_url"],
	):
		_attach(f.name, doc.doctype, doc.name, wanted.get(f.file_url))


# Photos taken with ErpCamera are named "<prefix>_<13-digit ms timestamp>.jpg".
CAMERA_FILE_RE = re.compile(r"_\d{13}\.jpe?g$", re.IGNORECASE)


def delete_unused_photos(doc, wanted):
	"""Delete camera photos attached to this document that no field refers to any more.

	Covers a photo the user deleted, a photo replaced by a retake and the photo of a
	deleted defect row. Only ErpCamera photos (CAMERA_FILE_RE) are touched; files the
	user attached by hand in the sidebar are left alone. Frappe removes the file on disk
	when no other File record shares it, and keeps a Deleted Document for restore.
	"""
	if doc.is_new() or not doc.name:
		return
	everything = None  # every value of the document and its rows, built only when needed
	for f in frappe.get_all(
		"File",
		filters={
			"attached_to_doctype": doc.doctype,
			"attached_to_name": doc.name,
			"is_private": 1,
			"is_folder": 0,
		},
		fields=["name", "file_url", "file_name"],
	):
		url = (f.file_url or "").split("?", 1)[0]
		if url in wanted:
			continue
		if not CAMERA_FILE_RE.search(f.file_name or url):
			continue
		if everything is None:
			# also look in fields wanted does not scan (text editors etc.)
			everything = json.dumps(doc.as_dict(), default=str, ensure_ascii=False)
		if url in everything:
			continue
		frappe.delete_doc("File", f.name, ignore_permissions=True)


def store_inline_signatures(doc, method=None):
	"""before_validate: turn signature data URLs into stored compact images (see module docstring)."""
	start = time.perf_counter()
	stored = 0
	before = None if doc.is_new() else doc.get_doc_before_save()
	for row in [doc, *doc.get_all_children()]:
		for df in row.meta.fields:
			if "signature" not in df.fieldname or df.fieldtype not in FILE_FIELDTYPES + INLINE_FIELDTYPES:
				continue
			value = row.get(df.fieldname)
			if not is_data_url(value):
				continue
			try:
				if df.fieldtype in FILE_FIELDTYPES:
					row.set(df.fieldname, save_signature_file(value, "%s-%s" % (row.doctype, df.fieldname)))
				elif row is doc and (before is None or before.get(df.fieldname) != value):
					row.set(df.fieldname, compact_data_url(value))
				else:
					continue
			except ValueError:
				frappe.throw(_("签名图片无效，请重新签名 / Invalid signature, please sign again"))
			stored += 1
	if stored:
		_logger().info(
			json.dumps(
				{
					"server": "store",
					"doctype": doc.doctype,
					"name": doc.name,
					"count": stored,
					"ms": int((time.perf_counter() - start) * 1000),
				},
				ensure_ascii=False,
			)
		)


def _logger():
	logger = frappe.logger("signature_timing", allow_site=True, max_size=1_000_000, file_count=5)
	logger.setLevel(logging.INFO)  # frappe.logger defaults to WARNING, which would drop these lines
	return logger


@frappe.whitelist(methods=["POST"])
def log_timing(data=None):
	"""Phone-side timings of one signature (ms per step); written to logs/<site>/signature_timing.log."""
	try:
		payload = json.loads(data) if isinstance(data, str) else (data or {})
	except ValueError:
		return
	if not isinstance(payload, dict):
		return
	entry = {}
	for key in TIMING_KEYS:
		value = payload.get(key)
		if isinstance(value, bool) or value is None:
			if value is not None:
				entry[key] = value
		elif isinstance(value, (int, float)):
			entry[key] = int(max(0, min(value, 10_000_000)))
		elif isinstance(value, str):
			entry[key] = value[:60]
	entry["user"] = frappe.session.user
	_logger().info(json.dumps(entry, ensure_ascii=False))
