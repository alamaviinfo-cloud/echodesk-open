"""Which spreadsheet column fills which field.

`auto_map` guesses from the header (exact synonym first, then the longest
synonym the header contains; a bilingual "Turkish / English" header is tried side
by side too, and counts only when its sides agree); the UI shows the guess, lets
people change it and sends the mapping back, where `check_mapping` validates it.
"""

from dataclasses import dataclass

from .reader import TableError
from .values import fold, fold_key

# Containment matches need a distinctive synonym: "tel" inside "hotel name" would be wrong.
_MIN_CONTAINED_LENGTH = 5


@dataclass(frozen=True)
class ImportField:
    key: str
    synonyms: tuple[str, ...]
    required: bool = False
    # Imported, but never shown back to people without the module's view_sensitive.
    sensitive: bool = False
    # Several columns may feed it (skills from "Beceri 1", "Beceri 2"…).
    multiple: bool = False


def _exact_index(fields: tuple[ImportField, ...]) -> dict[str, str]:
    index: dict[str, str] = {}
    for spec in fields:
        for word in (spec.key, *spec.synonyms):
            index.setdefault(fold_key(word), spec.key)
    return index


def _words_match(header_words: list[str], synonym_words: list[str]) -> bool:
    """Synonym words are prefixes of consecutive header words ("telefon" ↔ "Telefonu", Turkish suffixes).

    A one-word synonym only matches the header's first word: "Status" is a status, "Marital status" is not.
    """
    starts = [0] if len(synonym_words) == 1 else range(len(header_words) - len(synonym_words) + 1)
    return any(
        len(header_words) >= start + len(synonym_words)
        and all(header_words[start + j].startswith(word) for j, word in enumerate(synonym_words))
        for start in starts
    )


def _contained_match(header: str, fields: tuple[ImportField, ...], taken: set[str]) -> str | None:
    header_words = fold(header).split()
    best: tuple[int, str] | None = None
    for spec in fields:
        if spec.key in taken and not spec.multiple:
            continue
        for synonym in spec.synonyms:
            folded = fold(synonym)
            if len(folded) < _MIN_CONTAINED_LENGTH or not _words_match(header_words, folded.split()):
                continue
            if best is None or len(folded) > best[0]:
                best = (len(folded), spec.key)
    return best[1] if best else None


def _sides(title: str) -> list[str]:
    """A bilingual header's halves ("Ad Soyad / Full name", as a Google Form exports them), else none."""
    parts = [part.strip() for part in title.split(" / ")]
    return [part for part in parts if part] if len(parts) > 1 else []


def _side_match(title: str, exact: dict[str, str], fields: tuple[ImportField, ...]) -> tuple[str | None, bool]:
    """(the field, whether a side was an exact synonym) of a bilingual header. It counts only when every side that
    matches a field, exactly or by containment, names the same one ("E-posta / Email"); "Guardian / Phone" or
    "Note / Date of birth" is two questions, not one, and maps to nothing."""
    keys, exact_side = set(), False
    for side in _sides(title):
        key = exact.get(fold_key(side))
        exact_side = exact_side or bool(key)
        key = key or _contained_match(side, fields, set())
        if key:
            keys.add(key)
    return (next(iter(keys)) if len(keys) == 1 else None), exact_side


def _exact_match(title: str, exact: dict[str, str], fields: tuple[ImportField, ...]) -> str | None:
    """The whole header first (a synonym may hold " / " itself), then a bilingual one whose sides agree and one of
    them is an exact synonym."""
    key = exact.get(fold_key(title))
    if key:
        return key
    key, exact_side = _side_match(title, exact, fields)
    return key if exact_side else None


def _guess(title: str, exact: dict[str, str], fields: tuple[ImportField, ...], taken: set[str]) -> str | None:
    """The containment guess; a bilingual header's sides must agree here too, and a field already given to another
    column (single-value) is not given twice."""
    if _sides(title):
        key, _ = _side_match(title, exact, fields)
        if key is None or (key in taken and not any(spec.key == key and spec.multiple for spec in fields)):
            return None
        return key
    return _contained_match(title, fields, taken)


def auto_map(header: list[str], fields: tuple[ImportField, ...]) -> list[str | None]:
    """One field (or None) per column; a single-value field is given to its first column only."""
    exact = _exact_index(fields)
    by_key = {spec.key: spec for spec in fields}
    mapping: list[str | None] = [_exact_match(title, exact, fields) if title else None for title in header]
    taken: set[str] = set()
    for i, key in enumerate(mapping):
        if key is None:
            continue
        if key in taken and not by_key[key].multiple:
            mapping[i] = None
        taken.add(key)
    for i, title in enumerate(header):
        if mapping[i] is None and title:
            guess = _guess(title, exact, fields, taken)
            if guess:
                mapping[i] = guess
                taken.add(guess)
    return mapping


def check_mapping(mapping: list, header: list[str], fields: tuple[ImportField, ...]) -> list[str | None]:
    """A mapping sent by the client: same width as the header, known fields, single fields once."""
    if not isinstance(mapping, list) or len(mapping) != len(header):
        raise TableError("error.import.mapping_mismatch")
    by_key = {spec.key: spec for spec in fields}
    seen: set[str] = set()
    checked: list[str | None] = []
    for key in mapping:
        if key in (None, ""):
            checked.append(None)
            continue
        if not isinstance(key, str) or key not in by_key:
            raise TableError("error.import.unknown_field")
        if key in seen and not by_key[key].multiple:
            raise TableError("error.import.duplicate_field")
        seen.add(key)
        checked.append(key)
    return checked


def resolve_mapping(
    mapping: list | None, header: list[str], fields: tuple[ImportField, ...]
) -> tuple[list[str | None], list[str | None]]:
    """(chosen, guessed): the mapping the UI sent back, checked, or the guess when it sent none."""
    guessed = auto_map(header, fields)
    return (guessed if mapping is None else check_mapping(mapping, header, fields)), guessed


def columns_of(mapping: list[str | None]) -> dict[str, list[int]]:
    """Field → the column indexes that feed it, in sheet order."""
    columns: dict[str, list[int]] = {}
    for index, key in enumerate(mapping):
        if key:
            columns.setdefault(key, []).append(index)
    return columns
