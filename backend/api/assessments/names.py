"""Names and references as comparable keys, in any script.

Every letter counts: the shared spreadsheet `fold` keeps only a–z and digits, so two different non-Latin names would both
fold to "" and match. An empty key (a name with no letters) never matches anyone.
"""

import unicodedata

# Turkish dotted/dotless i fold to a plain i before casefolding ("İBRAHİM" = "ibrahim", "IŞIK" = "ışık").
_TURKISH_I = str.maketrans({"İ": "i", "ı": "i"})
# Arabic tatweel only stretches a word ("مـحمد" = "محمد").
_DROPPED = {"\u0640"}


def _is_latin(ch: str) -> bool:
    return unicodedata.name(ch, "").startswith("LATIN")


def text_key(text) -> str:
    """A comparable key for a name or a reference in any script: NFKC, Turkish i, casefold, accents dropped from
    Latin letters only (ş → s, é → e; an Arabic letter keeps its marks), every other character that is not
    a letter, mark or digit becomes a space, spaces collapsed. "" when nothing is left."""
    folded = unicodedata.normalize("NFKC", str(text or "")).translate(_TURKISH_I).casefold()
    out: list[str] = []
    after_latin = False
    for ch in unicodedata.normalize("NFKD", folded):
        category = unicodedata.category(ch)
        if category.startswith("M"):
            if not after_latin:
                out.append(ch)
        elif ch in _DROPPED or category == "Cf":
            continue
        elif category.startswith("L") or category == "Nd":
            out.append(ch)
            after_latin = _is_latin(ch)
        else:
            out.append(" ")
            after_latin = False
    return " ".join(unicodedata.normalize("NFC", "".join(out)).split())


def person_key(given: str, family: str = "") -> str:
    return text_key(f"{given} {family}")


def ref_key(text) -> str:
    """A reference or code as one key: `text_key` without spaces ("ESK-1" = "esk 1" = "ESK1")."""
    return text_key(text).replace(" ", "")


def scripts(key: str) -> set[str]:
    """The scripts a key is written in ("LATIN", "ARABIC", "CYRILLIC"…)."""
    return {unicodedata.name(ch, "").split(" ")[0] for ch in key if ch.isalpha()}
