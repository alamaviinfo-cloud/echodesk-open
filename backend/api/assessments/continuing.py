"""Whether a roster row of a new version still means the person of an earlier row, by what is written in both.

The form names the earlier row a row was filled from (`previous_member_id`), but anything may be typed over it: a
corrected spelling, or a newborn over a sibling. Siblings share a family name and twins a birth year, so neither carries
a link to a clearly different given name. A name written in another script cannot be compared letter by letter: it may be
the same name or another one."""

from difflib import SequenceMatcher
from enum import IntEnum

from .names import person_key, scripts, text_key

# A slip in a given name: one letter doubled, dropped, or changed in a long one ("Jennifer" / "Jennifar"). A letter
# changed in a short one ("Lina" / "Lena") may be a twin.
_SLIP = 0.8
_LIKE = 0.6
# How far a birth year may be off and still be a corrected one under the same full name. A child named after an older
# sibling or a parent is further away.
_YEAR_CORRECTION = 2


class Fit(IntEnum):
    OTHER = 0  # another person
    UNCLEAR = 1  # a correction or another person: somebody decides
    SAME = 2


def _near(a, b, slack: int) -> bool:
    return a is None or b is None or abs(a - b) <= slack


def fit(row: dict, given: str, family: str, year, gender: str = "") -> Fit:
    """How a new row fits the name, birth year and gender of an earlier row or of a person."""
    new_given, new_family, new_year = row["given_name"], row.get("family_name", ""), row.get("birth_year")
    if (new_given, new_family, new_year) == (given, family, year):
        return Fit.SAME  # also a name without letters, whose key is empty
    a, b = text_key(new_given), text_key(given)
    if not a or not b:
        return Fit.UNCLEAR
    if person_key(new_given, new_family) == person_key(given, family):
        # Only the birth year (or the split of the name) was corrected, or a namesake was born.
        return Fit.SAME if _near(new_year, year, _YEAR_CORRECTION) else Fit.UNCLEAR
    if a == b:
        return Fit.SAME if _near(new_year, year, 1) else Fit.UNCLEAR
    if not scripts(a) & scripts(b):
        return Fit.UNCLEAR
    likeness = SequenceMatcher(None, a, b).ratio()
    words, other_words = set(a.split()), set(b.split())
    if likeness > _SLIP or words < other_words or other_words < words:  # a second name added or dropped
        same_family = text_key(new_family) == text_key(family)
        another_gender = bool(gender and row.get("gender")) and gender != row["gender"]
        return Fit.SAME if same_family and _near(new_year, year, 0) and not another_gender else Fit.UNCLEAR
    return Fit.UNCLEAR if likeness >= _LIKE and _near(new_year, year, 1) else Fit.OTHER
