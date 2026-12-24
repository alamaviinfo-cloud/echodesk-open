"""The household members roster: each row is linked to a `Beneficiary` of the household, made into one, or left
for a person to decide:

1. a row that names a member (`beneficiary_id`) is linked to it (it must belong to the household);
2. a row the person marked `create_new` becomes a new member;
3. otherwise the household's members are compared: one exact match (same name key, birth years equal or
   unknown) links; a similar one (same first name with a near birth year, or a close full name) or several exact
   matches leave the row `review` with the candidates, and nobody is created until a person decides
   (`resolve_member`); no candidate at all creates the member.

Within one roster a person is taken once: a row whose only match is a person an earlier row of the same roster
already took (linked or created) waits for review with that person as candidate, never a second silent create.

A child with an orphan file is matched only for a saver who may see the child (`apps/orphans/shield.py`). For anyone
else the row goes the way it would if the child did not exist, usually a new member: a link, a review or a refusal
would tell them of the child. The child's id is kept on the row (`candidate_ids`) and shown only to people who may see
the child; they link the row to the child.

Reading a roster keeps to the same rule (`shown_link`). Whoever may not see the children of an organization that uses
child files is not told which person any settled row is: a missing link on one row would point at a hidden child, and a
false one would mislead. A row they may decide on still shows its candidates. A new version they make is matched by name again.
A field naming the earlier row would keep a renamed person, but it would also be a way to ask about one row at a time;
to keep someone whose name changed, the row names the person from the household's member list (`beneficiary_id`).

Names are compared by `text_key`, which keeps letters of every script (Arabic, Cyrillic…): the shared
spreadsheet `fold` keeps only a–z and digits, so two different non-Latin names would both fold to "" and match.
An empty key (a name with no letters) never matches anyone.
"""

import unicodedata
from difflib import SequenceMatcher

from fastapi import HTTPException

from apps.assessments.models import AssessmentMember
from apps.beneficiaries.models import Beneficiary
from apps.orphans import shield

_SIMILAR_RATIO = 0.85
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


def _birth_years(beneficiaries: list[Beneficiary]) -> dict:
    """A member's birth year: the date of birth, else the year a roster row last gave them."""
    years = {b.id: b.date_of_birth.year for b in beneficiaries if b.date_of_birth}
    missing = [b.id for b in beneficiaries if b.id not in years]
    if missing:
        rows = (
            AssessmentMember.objects.filter(beneficiary_id__in=missing, birth_year__isnull=False)
            .order_by("assessment__created_at")
            .values_list("beneficiary_id", "birth_year")
        )
        years.update(dict(rows))
    return years


def hidden_children(ids, sees_children: bool) -> set[str]:
    """Of these beneficiary ids, the children with an orphan file (as text); none for someone who may see them."""
    wanted = {str(value) for value in ids if value}
    if sees_children or not wanted:
        return set()
    found = Beneficiary.objects.filter(shield.has_file_q(), id__in=wanted).values_list("id", flat=True)
    return {str(pk) for pk in found}


def shows_links(charity, sees_children: bool) -> bool:
    """Whether a reader is told which person a roster row is."""
    return sees_children or not shield.child_files_in_use(charity)


def under_review(member: AssessmentMember, links: bool, hidden: set[str]) -> bool:
    """Whether the row waits for a decision as this reader sees it. Someone who is told no links sees only a row with
    a candidate they may see: any other row under review (the person left the register, or the only candidate is a
    hidden child) looks settled to them, as a row linked to a hidden child does."""
    if member.match_status != AssessmentMember.Match.REVIEW:
        return False
    return links or any(value not in hidden for value in member.candidate_ids or [])


def shown_link(member: AssessmentMember, links: bool, hidden: set[str]) -> tuple:
    """(beneficiary id, match status) of a roster row for a reader; `hidden` from `hidden_children`. (None, None): not
    told."""
    if links:
        return member.beneficiary_id, member.match_status
    return None, AssessmentMember.Match.REVIEW if under_review(member, links, hidden) else None


def _years_agree(a, b, slack: int = 0) -> bool:
    return a is None or b is None or abs(a - b) <= slack


class Matcher:
    """Matches roster rows against one household's current members (loaded once) and the people this roster
    created."""

    def __init__(self, household, *, sees_children: bool):
        self.household = household
        everyone = (
            list(Beneficiary.objects.filter(charity_id=household.charity_id, household=household))
            if household is not None
            else []
        )
        hidden = hidden_children([m.id for m in everyone], sees_children)
        self.members = [m for m in everyone if str(m.id) not in hidden]
        self.hidden = [m for m in everyone if str(m.id) in hidden]
        self.years = _birth_years(everyone)
        self.by_id = {m.id: m for m in self.members}
        self.keys = {m.id: person_key(m.first_name, m.last_name) for m in everyone}
        self.given = {m.id: text_key(m.first_name) for m in everyone}
        self.taken: set = set()

    def remember(self, person: Beneficiary, row: dict) -> None:
        """A person this roster just created: a later row of the same roster that matches them goes to review."""
        self.members.append(person)
        self.by_id[person.id] = person
        self.keys[person.id] = person_key(person.first_name, person.last_name)
        self.given[person.id] = text_key(person.first_name)
        self.years[person.id] = row.get("birth_year")
        self.taken.add(person.id)

    def _exact(self, people, key: str, year) -> list[Beneficiary]:
        return [m for m in people if key and self.keys[m.id] == key and _years_agree(year, self.years.get(m.id))]

    def _similar(self, people, key: str, given: str, year) -> list[Beneficiary]:
        return [
            m
            for m in people
            if (given and self.given[m.id] == given and _years_agree(year, self.years.get(m.id), slack=1))
            or (key and self.keys[m.id] and SequenceMatcher(None, key, self.keys[m.id]).ratio() >= _SIMILAR_RATIO)
        ]

    def match(self, row: dict) -> tuple[str, Beneficiary | None, list[str]]:
        """(match_status, beneficiary or None, candidate ids) for one row; the caller creates on "create". Hidden
        children never change the status or the person, they only join the ids."""
        status, person, candidates = self._match_seen(row)
        return status, person, candidates + self._hidden_ids(row, linked=person is not None)

    def _hidden_ids(self, row: dict, *, linked: bool) -> list[str]:
        key = person_key(row["given_name"], row.get("family_name", ""))
        year = row.get("birth_year")
        found = self._exact(self.hidden, key, year)
        if not found and not linked:
            found = self._similar(self.hidden, key, text_key(row["given_name"]), year)
        return [str(m.id) for m in found[:5]]

    def _match_seen(self, row: dict) -> tuple[str, Beneficiary | None, list[str]]:
        if row.get("beneficiary_id"):
            member = self.by_id.get(row["beneficiary_id"])
            if member is None:
                raise HTTPException(status_code=400, detail="error.assessments.member_not_in_household")
            self.taken.add(member.id)
            return AssessmentMember.Match.LINKED, member, []
        if row.get("create_new"):
            return "create", None, []
        key = person_key(row["given_name"], row.get("family_name", ""))
        given = text_key(row["given_name"])
        year = row.get("birth_year")
        free = [m for m in self.members if m.id not in self.taken]
        exact = self._exact(free, key, year)
        if len(exact) == 1:
            self.taken.add(exact[0].id)
            return AssessmentMember.Match.LINKED, exact[0], []
        candidates = exact or self._similar(free, key, given, year)
        if not candidates:
            # Only people an earlier row of this roster already took (or made) fit: the same person written twice
            # or a real namesake, a person decides.
            taken = [m for m in self.members if m.id in self.taken]
            candidates = self._exact(taken, key, year) or self._similar(taken, key, given, year)
        if candidates:
            return AssessmentMember.Match.REVIEW, None, [str(m.id) for m in candidates[:5]]
        return "create", None, []


def beneficiary_from_row(charity, user, household, row: dict) -> Beneficiary:
    """A new household member made from a roster row (through the beneficiaries service, so codes work
    as everywhere else)."""
    from api.beneficiaries.services import _create_beneficiary_sync

    data = {
        "household_id": household.id,
        "first_name": row["given_name"],
        "last_name": row.get("family_name", ""),
        "gender": row.get("gender", ""),
        "relation": row.get("relation", ""),
        "is_head": row.get("relation") == "head",
        "community": household.community,
        "source": "assessment",
    }
    created = _create_beneficiary_sync(charity, user, data)
    return Beneficiary.objects.get(id=created["id"])
