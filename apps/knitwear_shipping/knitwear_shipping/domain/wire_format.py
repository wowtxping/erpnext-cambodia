"""JSON presentation serialization for *trusted*, already validated page views.

This is not an API, authorization, input validation, or a secret-safe projection.
Callers must authorize and validate source data before constructing page views;
only serialize data intended for the recipient. Text remains untrusted plain text.

Decimal values are lossless strings; dates are ISO strings; unknowns remain null.
Permit usage is a display-only percentage truncated toward zero to two places,
with its exact ratio retained separately as integer strings. Alert colors come
from the domain model, never from the truncated display. Integers outside the
JavaScript safe range are strings so counts remain exact. Floats and non-finite
Decimals are rejected rather than silently losing precision.
"""
import json
from datetime import date
from decimal import Decimal
from fractions import Fraction


_SAFE_INTEGER = 2**53 - 1


def _percent(rate):
    # Integer arithmetic avoids ambient Decimal context and threshold rounding.
    scaled = abs(rate.numerator) * 10000 // rate.denominator
    sign = '-' if rate.numerator < 0 else ''
    return f'{sign}{scaled // 100}.{scaled % 100:02d}%'


def _wire(value):
    if value is None or isinstance(value, (str, bool)):
        return value
    if isinstance(value, int):
        return value if abs(value) <= _SAFE_INTEGER else str(value)
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError('non-finite Decimal cannot be serialized')
        return str(value)
    if type(value) is date:
        return value.isoformat()
    if isinstance(value, (list, tuple)):
        return [_wire(item) for item in value]
    if isinstance(value, dict):
        if any(not isinstance(key, str) for key in value):
            raise TypeError('wire object keys must be strings')
        if 'usage_rate' in value and ({'usage_display', 'usage_exact'} & value.keys()):
            raise ValueError('reserved usage metadata already present')
        result = {}
        for key, item in value.items():
            if key == 'usage_rate':
                if item is not None and not isinstance(item, Fraction):
                    raise TypeError('usage_rate must be a Fraction or None')
                display = _percent(item) if item is not None else None
                result['usage_rate'] = display  # compatibility with current renderer
                result['usage_display'] = display
                result['usage_exact'] = ({'numerator': str(item.numerator),
                                          'denominator': str(item.denominator)}
                                         if item is not None else None)
            else:
                result[key] = _wire(item)
        return result
    raise TypeError(f'unsupported wire value: {type(value).__name__}')


def encode(view):
    """Return strict JSON text for a trusted page_view model, without mutation."""
    return json.dumps(_wire(view), ensure_ascii=False, allow_nan=False)
