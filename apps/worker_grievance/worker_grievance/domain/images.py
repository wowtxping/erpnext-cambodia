"""Image validation and metadata removal (no Frappe imports).

Re-encoding decoded pixels is what strips EXIF, GPS, XMP and embedded
thumbnails. The original bytes are never stored.
"""

from __future__ import annotations

import io

from PIL import Image, ImageOps

from worker_grievance.constants import ALLOWED_IMAGE_FORMATS

MAX_PIXELS = 40_000_000
MAX_EDGE = 2400

Image.MAX_IMAGE_PIXELS = MAX_PIXELS


class ImageValidationError(ValueError):
	pass


def open_image(raw: bytes) -> Image.Image:
	try:
		probe = Image.open(io.BytesIO(raw))
		if probe.format not in ALLOWED_IMAGE_FORMATS:
			raise ImageValidationError("unsupported image type")
		if getattr(probe, "n_frames", 1) > 1:
			raise ImageValidationError("animated images are not supported")
		probe.verify()
	except ImageValidationError:
		raise
	except Exception as exc:
		raise ImageValidationError("file is not a valid image") from exc

	try:
		image = Image.open(io.BytesIO(raw))
		image.load()
	except Exception as exc:
		raise ImageValidationError("file is not a valid image") from exc

	if image.width * image.height > MAX_PIXELS:
		raise ImageValidationError("image resolution is too large")
	return image


def strip_and_reencode(raw: bytes) -> tuple[bytes, str]:
	"""Return (clean JPEG/PNG/WebP bytes, extension)."""
	image = open_image(raw)
	format_name = image.format
	extension = ALLOWED_IMAGE_FORMATS[format_name]

	try:
		image = ImageOps.exif_transpose(image)
	except Exception:
		# A malformed orientation tag must not block the report; the tag is
		# dropped with the rest of the metadata on re-encode.
		pass

	if max(image.width, image.height) > MAX_EDGE:
		image.thumbnail((MAX_EDGE, MAX_EDGE), Image.LANCZOS)

	buffer = io.BytesIO()
	if format_name == "JPEG":
		image.convert("RGB").save(
			buffer, format="JPEG", quality=86, optimize=True, progressive=True
		)
	elif format_name == "PNG":
		mode = "RGBA" if image.mode in ("RGBA", "LA", "P") else "RGB"
		image.convert(mode).save(buffer, format="PNG", optimize=True)
	else:
		mode = "RGBA" if image.mode in ("RGBA", "LA", "P") else "RGB"
		image.convert(mode).save(buffer, format="WEBP", quality=86, method=4)

	return buffer.getvalue(), extension
