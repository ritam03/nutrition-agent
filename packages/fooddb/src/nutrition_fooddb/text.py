"""Text normalisation shared by search and parsing. Handles Latin, Devanagari and Bengali."""

import re
import unicodedata

_DIGITS = str.maketrans("०१२३४५६७८९০১২৩৪৫৬৭৮৯", "01234567890123456789")
_SPACES = re.compile(r"\s+")


def _strip_plural(word: str) -> str:
    """'rotis' -> 'roti', 'eggs' -> 'egg'. Latin words only; 'ss' endings are kept."""
    if len(word) > 3 and word.isascii() and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text).translate(_DIGITS).lower()
    text = text.replace("'", "").replace("’", "")
    # Keep Indic combining marks: \w excludes some of them, so re-allow category M.
    cleaned = "".join(
        ch if (ch.isalnum() or ch in " ./" or unicodedata.category(ch).startswith("M"))
        else " "
        for ch in text
    )
    words = [_strip_plural(w.strip("./")) for w in _SPACES.split(cleaned.strip())]
    words = [w for w in words if w]
    return " ".join(words)
