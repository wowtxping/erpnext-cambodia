"""Offline URL syntax checks; no Drive access, permission or content verification.

This standalone primitive does not enforce source references or enable submission.
Treat the returned link as sensitive: it may contain a resource key or other token.
"""
from dataclasses import dataclass, field
import re
import unicodedata
from urllib.parse import unquote_to_bytes, urlsplit


@dataclass(frozen=True)
class DriveLink:
    link: str | None = field(repr=False)
    status: str


def validate_drive_link(link: str | None) -> DriveLink:
    """Return absent/unverified; raise a non-echoing ValueError for invalid links.

    Allowed authorities are the exact lower-case canonical Google hosts, optionally
    followed by :443. No normalization or network request is performed.
    """
    if link is None or link == '':
        return DriveLink(None, 'absent')
    if not isinstance(link, str):
        raise ValueError('invalid Drive link')
    try:
        if re.search(r'%(?![0-9A-Fa-f]{2})', link):
            raise ValueError
        decoded = unquote_to_bytes(link).decode('utf-8', errors='strict')
        for text in (link, decoded):
            if any(c.isspace() or unicodedata.category(c).startswith('C') or c == '\\' for c in text):
                raise ValueError
        parts = urlsplit(link)
        if not link.startswith('https://') or parts.scheme != 'https' or parts.netloc not in {
            'drive.google.com', 'drive.google.com:443',
            'docs.google.com', 'docs.google.com:443',
        }:
            raise ValueError
    except (ValueError, UnicodeError):
        raise ValueError('invalid Drive link') from None
    return DriveLink(link, 'unverified')
