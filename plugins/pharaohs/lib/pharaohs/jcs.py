"""JSON Canonicalization Scheme (RFC 8785), standard library only.

``canonicalize(value)`` returns the canonical UTF-8 bytes of a JSON value that Python's ``json`` module produced or
that a caller built from ``dict``, ``list``, ``str``, ``int``, ``float``, ``bool`` and ``None``:

- object members are sorted by the UTF-16 code units of their names, recursively;
- strings are written as ECMAScript's ``JSON.stringify`` writes them: only ``"``, ``\\`` and U+0000 to U+001F are
  escaped, with the short forms ``\\b \\t \\n \\f \\r`` where they exist and lowercase ``\\u00xx`` otherwise;
- numbers are IEEE 754 doubles written as ECMAScript's ``Number.prototype.toString`` writes them.

Values that I-JSON (RFC 7493) does not allow are refused with :class:`CanonicalizationError`: NaN and the
infinities, integers that a double cannot hold exactly, lone surrogates and non-string object keys.
"""

from __future__ import annotations

import json
import math
from decimal import Decimal
from typing import Any

__all__ = ["CanonicalizationError", "canonicalize", "loads_strict", "number"]

_SHORT_ESCAPES = {0x08: "\\b", 0x09: "\\t", 0x0A: "\\n", 0x0C: "\\f", 0x0D: "\\r", 0x22: '\\"', 0x5C: "\\\\"}


class CanonicalizationError(ValueError):
    """The value has no canonical form under RFC 8785."""


def _utf16_key(name: str) -> bytes:
    return name.encode("utf-16-be", "surrogatepass")


def _string(text: str) -> str:
    out = ['"']
    for char in text:
        code = ord(char)
        if 0xD800 <= code <= 0xDFFF:
            raise CanonicalizationError("lone surrogate in string")
        if code in _SHORT_ESCAPES:
            out.append(_SHORT_ESCAPES[code])
        elif code < 0x20:
            out.append(f"\\u{code:04x}")
        else:
            out.append(char)
    out.append('"')
    return "".join(out)


def number(value: float | int) -> str:
    """ECMAScript ``Number.prototype.toString`` of the double ``value``."""
    if isinstance(value, int) and not isinstance(value, bool):
        try:
            as_float = float(value)
        except OverflowError:
            # str() of a very long integer raises ValueError, so report its size in bits.
            raise CanonicalizationError(f"integer of {value.bit_length()} bits is outside the double range") from None
        if as_float != value:
            raise CanonicalizationError(f"integer {value} is not exactly representable as a double")
        value = as_float
    if math.isnan(value) or math.isinf(value):
        raise CanonicalizationError("NaN and Infinity have no JSON form")
    if value == 0:
        return "0"
    if value < 0:
        return "-" + number(-value)
    # repr() is the shortest string that reads back as the same double, as ECMAScript requires.
    _sign, digit_tuple, exponent = Decimal(repr(value)).as_tuple()
    digits = "".join(map(str, digit_tuple)).rstrip("0")
    assert isinstance(exponent, int)
    exponent += len(digit_tuple) - len(digits)
    k = len(digits)
    n = exponent + k  # the decimal point sits after n digits
    if k <= n <= 21:
        return digits + "0" * (n - k)
    if 0 < n <= 21:
        return digits[:n] + "." + digits[n:]
    if -6 < n <= 0:
        return "0." + "0" * (-n) + digits
    shown = n - 1
    mantissa = digits[0] + ("." + digits[1:] if k > 1 else "")
    return f"{mantissa}e{'+' if shown > 0 else '-'}{abs(shown)}"


def _write(value: Any, out: list[str]) -> None:
    if value is None:
        out.append("null")
    elif value is True:
        out.append("true")
    elif value is False:
        out.append("false")
    elif isinstance(value, str):
        out.append(_string(value))
    elif isinstance(value, (int, float)):
        out.append(number(value))
    elif isinstance(value, (list, tuple)):
        out.append("[")
        for index, item in enumerate(value):
            if index:
                out.append(",")
            _write(item, out)
        out.append("]")
    elif isinstance(value, dict):
        for key in value:
            if not isinstance(key, str):
                raise CanonicalizationError("object keys must be strings")
        out.append("{")
        for index, key in enumerate(sorted(value, key=_utf16_key)):
            if index:
                out.append(",")
            out.append(_string(key))
            out.append(":")
            _write(value[key], out)
        out.append("}")
    else:
        raise CanonicalizationError(f"{type(value).__name__} is not a JSON value")


def canonicalize(value: Any) -> bytes:
    """The RFC 8785 canonical form of ``value``, as UTF-8 bytes."""
    out: list[str] = []
    _write(value, out)
    return "".join(out).encode("utf-8")


def _no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, item in pairs:
        if key in result:
            raise CanonicalizationError(f"duplicate object key {key!r}")
        result[key] = item
    return result


def _no_constant(name: str) -> Any:
    raise CanonicalizationError(f"{name} is not JSON")


_INT_DIGITS = 4300  # CPython's default limit for int(str)


def loads_strict(text: str) -> Any:
    """Parse I-JSON: duplicate keys and the NaN and Infinity literals are refused."""
    return json.loads(text, object_pairs_hook=_no_duplicates, parse_constant=_no_constant, parse_int=_parse_int)


def _parse_int(text: str) -> int | float:
    """Like JavaScript, an integer too long to convert becomes a double (here infinity) instead of an error."""
    return int(text) if len(text) <= _INT_DIGITS else float(text)
