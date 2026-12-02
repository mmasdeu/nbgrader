"""Reading the dates of Moodle's grading worksheet.

Moodle writes the date of the last modification of a submission in the language and the time zone of the
person who downloads the worksheet, for example ``dilluns, 5 de desembre de 2022, 10:30`` (Catalan),
``lunes, 5 de diciembre de 2022, 10:30`` (Spanish) or ``Monday, 5 December 2022, 10:30 AM`` (English).
"""
import re
import unicodedata

from datetime import datetime, timezone
from typing import Optional
from zoneinfo import ZoneInfo

#: The first three letters of the months, in Catalan, Spanish and English.
_MONTHS = {
    # Catalan
    "gen": 1, "feb": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6, "jul": 7, "ago": 8, "set": 9, "oct": 10,
    "nov": 11, "des": 12,
    # Spanish
    "ene": 1, "may": 5, "sep": 9, "dic": 12,
    # English
    "jan": 1, "apr": 4, "aug": 8, "dec": 12,
}

_LONG_DATE = re.compile(r"(\d{1,2})\s+(?:de\s+|d')?([a-z]+)\.?\s+(?:de\s+)?(\d{4})")
_NUMERIC_DATE = re.compile(r"(\d{1,4})[-/.](\d{1,2})[-/.](\d{1,4})")
_TIME = re.compile(r"(\d{1,2})[:.](\d{2})(?::(\d{2}))?\s*([ap])\.?\s*m\.?")
_TIME_24 = re.compile(r"(\d{1,2}):(\d{2})(?::(\d{2}))?")


def _plain(text: str) -> str:
    """Lower case, without accents, with simple spaces."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text.casefold().replace("’", "'")).strip()


def parse_moodle_datetime(text: str, tz_name: str = "Europe/Madrid") -> Optional[datetime]:
    """The date and time written in the worksheet, as a time zone aware UTC datetime, or None if it
    cannot be read (an empty cell, ``-``, a language that is not known, ...).

    ``tz_name`` is the time zone of the person who downloaded the worksheet (Moodle shows the times in it).
    """
    if not text or not text.strip() or text.strip() in ("-", "—"):
        return None
    plain = _plain(text)

    day = month = year = None
    match = _NUMERIC_DATE.search(plain)
    if match:
        a, b, c = (int(x) for x in match.groups())
        if a > 31:           # 2022-12-05
            year, month, day = a, b, c
        else:                # 05/12/2022 (day first, as in Catalan and Spanish)
            day, month, year = a, b, c
            if month > 12 >= day:
                day, month = month, day
    else:
        match = _LONG_DATE.search(plain)
        if match and match.group(2)[:3] in _MONTHS:
            day, month, year = int(match.group(1)), _MONTHS[match.group(2)[:3]], int(match.group(3))
    if day is None:
        return None

    hour = minute = second = 0
    rest = plain[match.end():]
    t12 = _TIME.search(rest)
    if t12:
        hour, minute, second = int(t12.group(1)) % 12, int(t12.group(2)), int(t12.group(3) or 0)
        if t12.group(4) == "p":
            hour += 12
    else:
        t24 = _TIME_24.search(rest)
        if t24:
            hour, minute, second = int(t24.group(1)), int(t24.group(2)), int(t24.group(3) or 0)
    try:
        local = datetime(year, month, day, hour, minute, second, tzinfo=ZoneInfo(tz_name))
    except (ValueError, KeyError):
        return None
    return local.astimezone(timezone.utc)
