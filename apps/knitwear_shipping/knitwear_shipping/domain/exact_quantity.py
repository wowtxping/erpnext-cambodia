"""Private, context-independent decimal text codec; not a quota implementation.

Temporary conservative limits: 12 integer digits, 6 fractional digits, and
32 input characters. These are NOT a user-approved database schema. Input
decoding accepts ASCII unsigned fixed-point text with leading/trailing zeroes.
Encoding accepts only canonical bounded text, not Decimal objects: Python's
Decimal API does not expose coefficient length and exponent together without
potentially allocating the entire coefficient. Scale is checked without
stripping zeroes; values are never rounded. Signed zero is rejected.

Kinds specify numeric policy only. Callers MUST separately preserve and check
currency codes and measurement units; this codec does not convert, associate,
or compare them. PCS and panels must be whole. No database safety is implied.
"""
import re
from decimal import Decimal


_KINDS = frozenset(('amount', 'weight', 'quantity', 'pcs', 'panels'))
_TEXT = re.compile(r'[0-9]+(?:\.[0-9]+)?', re.ASCII)


def _check_kind(kind):
    if type(kind) is not str:
        raise TypeError('kind must be a plain string')
    if kind not in _KINDS:
        raise ValueError('unknown numeric kind')


def decode(text, kind):
    """Decode bounded unsigned fixed-point text into an exact Decimal."""
    _check_kind(kind)
    if type(text) is not str:
        raise TypeError('text must be a plain string')
    if len(text) > 32 or not _TEXT.fullmatch(text):
        raise ValueError('invalid decimal text')
    integer, _, fraction = text.partition('.')
    if len(integer.lstrip('0')) > 12 or len(fraction) > 6:
        raise ValueError('decimal exceeds digit or scale limit')
    if kind in ('pcs', 'panels') and any(c != '0' for c in fraction):
        raise ValueError('count must be whole')
    return Decimal(text)


def encode(value, kind):
    """Validate and return canonical bounded fixed-point text, never a Decimal.

    Callers must retain or produce bounded canonical text at their input boundary;
    converting an untrusted Decimal to text beforehand can itself exhaust memory.
    """
    decode(value, kind)
    integer, _, fraction = value.partition('.')
    if (len(integer) > 1 and integer[0] == '0') or (fraction and fraction[-1] == '0'):
        raise ValueError('text must be canonical')
    return value
