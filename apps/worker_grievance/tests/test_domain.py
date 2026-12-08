from __future__ import annotations

import io
import json
import sys
import unittest
from pathlib import Path

from PIL import Image, ImageDraw
from PIL.PngImagePlugin import PngInfo

from worker_grievance.constants import CATEGORIES
from worker_grievance.domain.codes import (
	ALPHABET,
	CODE_LENGTH,
	format_code,
	generate_code,
	hash_code,
	is_valid_code,
	normalize_code,
)
from worker_grievance.domain.images import ImageValidationError, strip_and_reencode
from worker_grievance.domain.public import public_grievance, public_message
from worker_grievance.domain.validation import InvalidInput, clean_category, clean_content

APP_ROOT = Path(__file__).resolve().parents[1]


class CodeTests(unittest.TestCase):
	def test_generated_codes_are_valid_and_unique(self):
		codes = {generate_code() for _ in range(2000)}
		self.assertEqual(len(codes), 2000)
		for code in codes:
			self.assertEqual(len(code), CODE_LENGTH)
			self.assertTrue(set(code) <= set(ALPHABET))
			self.assertTrue(is_valid_code(code))
			self.assertEqual(format_code(code).replace("-", ""), code)

	def test_ambiguous_characters_are_excluded(self):
		for forbidden in "ILOU":
			self.assertNotIn(forbidden, ALPHABET)

	def test_normalization_accepts_pasted_and_confusable_input(self):
		code = generate_code()
		pretty = format_code(code).lower()
		self.assertEqual(normalize_code(pretty), code)
		self.assertEqual(normalize_code(f"  {pretty}  "), code)
		self.assertEqual(normalize_code(code.replace("0", "O").replace("1", "I")), code)
		self.assertEqual(normalize_code("not a code!"), "N0TAC0DE")

	def test_invalid_formats_are_rejected(self):
		for value in ("", None, 123, "ABC", "ABCD-EFGH-JKLMN", "ABCD-EFGH-JKLU"):
			self.assertFalse(is_valid_code(value))

	def test_hash_is_stable_and_secret_dependent(self):
		code = generate_code()
		first = hash_code(code, "site-secret")
		self.assertEqual(first, hash_code(format_code(code), "site-secret"))
		self.assertEqual(len(first), 64)
		self.assertNotIn(code, first)
		self.assertNotEqual(first, hash_code(code, "another-secret"))
		with self.assertRaises(ValueError):
			hash_code(code, "")

	def test_known_vector(self):
		# Guards against an accidental change to the HMAC construction, which
		# would invalidate every issued query code after an upgrade.
		self.assertEqual(
			hash_code("ABCD-EFGH-JKLM", "test-secret"),
			"ce532647d84b474970ac4d00fc70d876331c9fb51dd174c2ff3c7f94ccd3e3f3",
		)


class ValidationTests(unittest.TestCase):
	def test_content_is_trimmed_and_bounded(self):
		self.assertEqual(clean_content("  hello  "), "hello")
		self.assertEqual(clean_content("a\r\nb"), "a\nb")
		with self.assertRaises(InvalidInput):
			clean_content(" ")
		with self.assertRaises(InvalidInput):
			clean_content("x" * 20001)
		with self.assertRaises(InvalidInput):
			clean_content(None)

	def test_category_must_be_known_or_blank(self):
		for category in CATEGORIES:
			self.assertEqual(clean_category(category), category)
		self.assertEqual(clean_category(""), "")
		with self.assertRaises(InvalidInput):
			clean_category("made up")


class PublicProjectionTests(unittest.TestCase):
	def test_internal_fields_never_leave_the_server(self):
		doc = {
			"name": "WG-2026-00001",
			"category": "工资与福利",
			"content": "The line stopped and we were not paid.",
			"status": "调查中",
			"received_on": "2026-11-30 20:00:00",
			"closed_on": None,
			"handler": "compliance@example.com",
			"first_response_on": "2026-12-01 08:00:00",
			"internal_findings": "SECRET-INTERNAL-FINDING",
			"corrective_action": "SECRET-CORRECTIVE-ACTION",
			"query_code_hash": "a" * 64,
			"owner": "grievance-system@example.invalid",
			"modified_by": "someone@example.com",
		}
		payload = public_grievance(doc, [], [])
		self.assertEqual(
			set(payload),
			{"id", "category", "content", "status", "received_on", "closed_on", "evidence", "messages"},
		)
		serialized = json.dumps(payload)
		for secret in (
			"SECRET-INTERNAL-FINDING",
			"SECRET-CORRECTIVE-ACTION",
			"compliance@example.com",
			"grievance-system@example.invalid",
			"a" * 64,
			"first_response_on",
		):
			self.assertNotIn(secret, serialized)

	def test_message_projection_uses_allow_list(self):
		message = public_message(
			{
				"name": "WGM-2026-00001",
				"direction": "合规部门",
				"content": "We are looking into this.",
				"sent_on": "2026-12-01 09:00:00",
				"author_user": "officer@example.com",
				"evidence": [{"id": "FILE-1"}],
			}
		)
		self.assertEqual(
			set(message), {"id", "direction", "content", "sent_on", "evidence"}
		)
		self.assertNotIn("officer@example.com", json.dumps(message))


class ImageTests(unittest.TestCase):
	def _jpeg(self, size=(320, 240)) -> bytes:
		image = Image.new("RGB", size, (180, 210, 190))
		ImageDraw.Draw(image).rectangle((20, 20, 120, 100), fill=(200, 30, 40))
		exif = Image.Exif()
		exif[0x0131] = "SECRET-SOFTWARE-TAG"  # Software
		exif[0x010E] = "SECRET-DESCRIPTION"  # ImageDescription
		buffer = io.BytesIO()
		image.save(buffer, format="JPEG", exif=exif)
		return buffer.getvalue()

	def test_jpeg_exif_is_removed_and_orientation_is_dropped(self):
		raw = self._jpeg()
		self.assertIn(b"SECRET-SOFTWARE-TAG", raw)
		clean, extension = strip_and_reencode(raw)
		self.assertEqual(extension, ".jpg")
		self.assertNotIn(b"SECRET-SOFTWARE-TAG", clean)
		self.assertNotIn(b"SECRET-DESCRIPTION", clean)
		out = Image.open(io.BytesIO(clean))
		self.assertEqual(out.format, "JPEG")
		self.assertEqual(len(out.getexif()), 0)

	def test_png_text_chunks_are_removed(self):
		image = Image.new("RGBA", (64, 64), (10, 20, 30, 255))
		info = PngInfo()
		info.add_text("Comment", "SECRET-PNG-COMMENT")
		buffer = io.BytesIO()
		image.save(buffer, format="PNG", pnginfo=info)
		raw = buffer.getvalue()
		self.assertIn(b"SECRET-PNG-COMMENT", raw)
		clean, extension = strip_and_reencode(raw)
		self.assertEqual(extension, ".png")
		self.assertNotIn(b"SECRET-PNG-COMMENT", clean)
		self.assertEqual(Image.open(io.BytesIO(clean)).format, "PNG")

	def test_webp_is_supported_and_large_images_are_resized(self):
		image = Image.new("RGB", (3000, 300), (12, 34, 56))
		buffer = io.BytesIO()
		image.save(buffer, format="WEBP", quality=80)
		clean, extension = strip_and_reencode(buffer.getvalue())
		self.assertEqual(extension, ".webp")
		out = Image.open(io.BytesIO(clean))
		self.assertEqual(out.format, "WEBP")
		self.assertLessEqual(max(out.size), 2400)

	def test_animated_and_non_image_payloads_are_rejected(self):
		first = Image.new("RGB", (32, 32), (255, 0, 0))
		second = Image.new("RGB", (32, 32), (0, 255, 0))
		buffer = io.BytesIO()
		first.save(
			buffer,
			format="WEBP",
			save_all=True,
			append_images=[second],
			duration=100,
			loop=0,
		)
		with self.assertRaises(ImageValidationError):
			strip_and_reencode(buffer.getvalue())
		with self.assertRaises(ImageValidationError):
			strip_and_reencode(b"<html>not an image</html>")
		with self.assertRaises(ImageValidationError):
			strip_and_reencode(b"")


if __name__ == "__main__":
	unittest.main()
