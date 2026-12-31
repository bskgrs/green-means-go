"""Exact token arithmetic. Binary64 is decoded only for historical auditing."""

import json
import math
import re
from fractions import Fraction

SAFE_INTEGER = 9007199254740991
LEVELS = (Fraction(1, 10), Fraction(1, 2), Fraction(9, 10))
NUMBER = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?", re.ASCII)


class IntegrityStop(ValueError):
    """A mandatory integrity failure, never a scientific abstention."""


class NumberToken(str):
    """Original JSON number lexeme, distinct from a JSON string."""


def parse_json_token(token):
    if not isinstance(token, str) or NUMBER.fullmatch(token) is None:
        raise IntegrityStop("INVALID_NUMERIC_TOKEN")
    try:
        return Fraction(token)
    except (ValueError, OverflowError, MemoryError) as exc:
        raise IntegrityStop("EXACT_NUMERIC_CAPACITY") from exc


def canonical_decimal(value):
    if not isinstance(value, Fraction):
        raise IntegrityStop("EXACT_FRACTION_REQUIRED")
    numerator, denominator = value.numerator, value.denominator
    twos = fives = 0
    while denominator % 2 == 0:
        denominator //= 2
        twos += 1
    while denominator % 5 == 0:
        denominator //= 5
        fives += 1
    if denominator != 1:
        raise IntegrityStop("NONTERMINATING_DECIMAL")
    scale = max(twos, fives)
    coefficient = abs(numerator) * 2 ** (scale - twos) * 5 ** (scale - fives)
    digits = str(coefficient)
    if scale:
        digits = digits.zfill(scale + 1)
        digits = (digits[:-scale] + "." + digits[-scale:]).rstrip("0").rstrip(".")
    return ("-" if numerator < 0 else "") + digits


def subtract_exact(target_token, origin_token):
    return parse_json_token(target_token) - parse_json_token(origin_token)


def rational_to_record(value):
    if not isinstance(value, Fraction):
        raise IntegrityStop("EXACT_RATIONAL_REQUIRED")
    if abs(value.numerator) > SAFE_INTEGER or value.denominator > SAFE_INTEGER:
        raise IntegrityStop("SAFE_INTEGER_OVERFLOW")
    return {"numerator": value.numerator, "denominator": value.denominator}


def audit_rational_to_record(value):
    if not isinstance(value, Fraction):
        raise IntegrityStop("EXACT_AUDIT_RATIONAL_REQUIRED")
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def binary_fraction(token):
    parse_json_token(token)
    try:
        value = float(token)
    except (ValueError, OverflowError) as exc:
        raise IntegrityStop("INVALID_HISTORICAL_BINARY") from exc
    if not math.isfinite(value):
        raise IntegrityStop("NONFINITE_HISTORICAL_BINARY")
    return Fraction.from_float(value)


def binary_audit(error_token, decimal_residual):
    return audit_rational_to_record(binary_fraction(error_token) - decimal_residual)


def type1_ranks(m):
    if type(m) is not int or m < 0:
        raise IntegrityStop("INVALID_HISTORY_COUNT")
    if m == 0:
        return None
    rational_to_record(Fraction(1, m))
    return tuple((m * p.numerator + p.denominator - 1) // p.denominator for p in LEVELS)


def type1_values(values):
    if any(not isinstance(v, Fraction) for v in values):
        raise IntegrityStop("INEXACT_RESIDUAL")
    ranks = type1_ranks(len(values))
    if ranks is None:
        return None
    ordered = sorted(values)
    return tuple(ordered[k - 1] for k in ranks)


def read_token_json(text):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise IntegrityStop("DUPLICATE_JSON_KEY")
            result[key] = value
        return result

    def invalid(_):
        raise IntegrityStop("NONFINITE_JSON")

    try:
        return json.loads(text, parse_int=NumberToken, parse_float=NumberToken,
                          parse_constant=invalid, object_pairs_hook=pairs)
    except (ValueError, UnicodeError) as exc:
        if isinstance(exc, IntegrityStop):
            raise
        raise IntegrityStop("INVALID_JSON") from exc
