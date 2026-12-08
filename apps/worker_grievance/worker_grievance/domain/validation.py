"""Pure input validation shared by the API and offline tests."""

from __future__ import annotations

from worker_grievance.constants import CATEGORIES

MAX_CONTENT_LENGTH = 20000
MIN_CONTENT_LENGTH = 2


class InvalidInput(ValueError):
	pass


def clean_content(raw: object, max_length: int = MAX_CONTENT_LENGTH) -> str:
	if not isinstance(raw, str):
		raise InvalidInput("content must be text")
	value = raw.replace("\r\n", "\n").replace("\r", "\n").strip()
	if len(value) < MIN_CONTENT_LENGTH:
		raise InvalidInput("content is required")
	if len(value) > max_length:
		raise InvalidInput("content is too long")
	return value


def clean_category(raw: object) -> str:
	if raw is None or raw == "":
		return ""
	if not isinstance(raw, str):
		raise InvalidInput("invalid category")
	value = raw.strip()
	if value not in CATEGORIES:
		raise InvalidInput("invalid category")
	return value
