"""Anonymous query-code primitives (no Frappe imports).

The code is a 60-bit random value rendered in Crockford base32 (12 characters,
no I/L/O/U). Only an HMAC-SHA256 digest is persisted. The HMAC key is the
site's ``encryption_key``, which lives in site_config.json and is never stored
in the database, so a stolen database dump cannot be brute-forced offline
without also stealing the site configuration.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets

ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
CODE_LENGTH = 12
CODE_BITS = CODE_LENGTH * 5

_NON_ALNUM = re.compile(r"[^A-Z0-9]")
_HASH_CONTEXT = b"worker-grievance:v1:"


def generate_code() -> str:
	"""Return a fresh 60-bit code without separators."""
	return "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))


def normalize_code(raw: object) -> str:
	"""Normalize user input: uppercase, strip separators, fix common typos.

	O/0, I/1 and L/1 are visually confusable; mapping them keeps the accepted
	space at 32**12 values and only makes a correct code easier to type.
	"""
	if not isinstance(raw, str):
		return ""
	value = _NON_ALNUM.sub("", raw.upper())
	return value.replace("O", "0").replace("I", "1").replace("L", "1")


def is_valid_code(raw: object) -> bool:
	value = normalize_code(raw)
	return len(value) == CODE_LENGTH and all(char in ALPHABET for char in value)


def format_code(raw: object) -> str:
	"""Render a code as XXXX-XXXX-XXXX for display/copy."""
	value = normalize_code(raw)
	if not is_valid_code(value):
		return ""
	return "-".join(value[index : index + 4] for index in range(0, CODE_LENGTH, 4))


def hash_code(raw: object, secret: str | bytes) -> str:
	if isinstance(secret, str):
		secret = secret.encode("utf-8")
	if not secret:
		raise ValueError("query code hashing requires a non-empty secret")
	value = normalize_code(raw)
	message = _HASH_CONTEXT + value.encode("ascii")
	return hmac.new(secret, message, hashlib.sha256).hexdigest()
