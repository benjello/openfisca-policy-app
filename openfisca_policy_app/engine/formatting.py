"""Number formatting by language, for display only (exports keep raw numbers).

>>> format_number(345097.237, "fr", 1), format_number(345097.237, "en", 1)
('345\u202f097,2', '345,097.2')
>>> format_percent(0.1234, "fr"), format_percent(float("nan"), "en")
('12,3\u00a0%', '—')
>>> format_number(2798309.5, "es", 1), format_percent(0.1, "es")
('2.798.309,5', '10,0\u00a0%')
>>> format_number(-0.04, "fr", 1)
'0,0'
>>> format_number(345097.237, "ar", 1), format_percent(0.1234, "ar")
('345\u202f097,2', '12,3%')
"""

from __future__ import annotations

import math

#: Thousands separator and decimal mark by language (``fr``: narrow no-break space, comma; ``es``: point, comma,
#: as in Paraguay, Argentina, Colombia… — not Mexico, which writes like ``en``; ``ar``: Western digits, as in
#: Maghreb official texts, with the separators of ``fr``: same figures in the Arabic and French versions).
SEPARATORS = {"fr": ("\u202f", ","), "en": (",", "."), "es": (".", ","), "ar": ("\u202f", ",")}
#: Languages that put a no-break space before ``%``.
SPACED_PERCENT = ("fr", "es")
DEFAULT_LANGUAGE = "fr"
MISSING = "—"


def format_number(value, language: str | None = None, digits: int = 0, sign: bool = False) -> str:
    """``value`` with ``digits`` decimals and the separators of ``language``; ``—`` when not a finite number.
    ``sign``: show ``+`` for a positive value (deltas). A value that rounds to zero is shown without sign."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return MISSING
    if not math.isfinite(number):
        return MISSING
    thousands, decimal = SEPARATORS.get(language or DEFAULT_LANGUAGE, SEPARATORS[DEFAULT_LANGUAGE])
    if round(number, digits) == 0:
        number = 0.0
    text = f"{abs(number):,.{digits}f}".replace(",", "\x00").replace(".", decimal).replace("\x00", thousands)
    if number < 0:
        return "-" + text
    return ("+" + text) if sign and number > 0 else text


def format_percent(share, language: str | None = None, digits: int = 1, sign: bool = False) -> str:
    """``share`` (``0.123`` = 12.3 %) in percent, with the typography of ``language``."""
    text = format_number(share * 100 if _finite(share) else share, language, digits, sign)
    if text == MISSING:
        return text
    return text + ("\u00a0%" if (language or DEFAULT_LANGUAGE) in SPACED_PERCENT else "%")


def _finite(value) -> bool:
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False
