"""Text folding and fuzzy matching for names.

`fold_ascii` gives a case- and accent-free form: "Kış GIDA İstasyonu" → "kis gida istasyonu", "Ölçüm" → "olcum".
Compatibility forms fold too (NFKD: "ﬁ" → "fi", full-width letters → ASCII). Letters without a decomposition stay ("ß",
"ø", Arabic letters; their vowel marks go). It runs in Python, never as a database function, so every database gives the
same answer.
"""

import unicodedata

# Turkish casing first (str.lower() maps "I" to "i" and "İ" to "i" + U+0307).
_TURKISH_LOWER = str.maketrans({"I": "ı", "İ": "i"})
_DOTLESS = str.maketrans({"ı": "i"})


def fold_ascii(text: str) -> str:
    """Case- and accent-free form for exact matching in any language."""
    lowered = (text or "").translate(_TURKISH_LOWER).lower()
    decomposed = unicodedata.normalize("NFKD", lowered)
    return "".join(c for c in decomposed if unicodedata.category(c) != "Mn").translate(_DOTLESS)


def trigrams(text: str) -> set[str]:
    """pg_trgm's trigrams of an already folded text: each word padded with two spaces before, one after."""
    out: set[str] = set()
    for word in "".join(c if c.isalnum() else " " for c in text).split():
        padded = f"  {word} "
        out.update(padded[i : i + 3] for i in range(len(padded) - 2))
    return out


def similarity(a: str, b: str) -> float:
    """pg_trgm `similarity()` over folded texts: shared trigrams / all trigrams (0..1)."""
    left, right = trigrams(a), trigrams(b)
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)
