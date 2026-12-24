"""The household members roster: each row is linked to a `Beneficiary` of the household, made into one, or left
for a person to decide:

1. a row that names a member (`beneficiary_id`) is linked to it (it must belong to the household);
2. a row the person marked `create_new` becomes a new member;
3. a row of a new version that continues a row of the version it is based on keeps what that row had (below);
4. otherwise the household's members are compared: one exact match (same name key, birth years equal or
   unknown) links; a similar one (same first name with a near birth year, or a close full name) or several exact
   matches leave the row `review` with the candidates, and nobody is created until a person decides
   (`resolve_member`); no candidate at all creates the member.

Within one roster a person is taken once: a row whose only match is a person another row of the same roster
already took (linked or created) waits for a decision, never a second silent create.

A child with an orphan file is matched for a saver who may see the child (`apps/orphans/shield.py`), and for anyone else
only as someone on an earlier roster of the household (below). A child who was on none goes the way they would if they
did not exist, usually a new member: a link, a review or a refusal would tell the saver of the child. The
child's id is kept on the row (`candidate_ids`) and shown only to people who may see the child; they link the row to the
child.

Reading a roster keeps to the same rule (`shown_link`). Whoever may not see the children of an organization that uses
child files is not told which person any settled row is: a missing link on one row would point at a hidden child, and a
false one would mislead.

A new version (`based_on_id`) keeps what its saver was not told. A row without a person continues the one earlier row
with the same name and birth year, or else the row it names (`previous_member_id`) if it still means that person
(`continuing.fit`), and takes over that row's link or its wait. A clearly different given name is a new person. Unclear
which, the row waits (`unclear`), whoever it is about. An id that is no row of that version is ignored.

Every other row of a saver who is told no links, with or without `based_on_id`, is compared with the people on all
earlier rosters of the household, by each name written there. The hidden children among them count like anybody else,
and so do people who are gone: removed from the register or moved to another household (`former_id`). One exact match
settles the row, and nobody is made; for a person who is gone the row waits for someone who is told the links. A row that
only resembles one of them waits without saying whom it resembles. So the same thing typed about a child with a file,
about a sibling and about someone who left gets the same answer.

Names are compared by `names.text_key`.
"""

from dataclasses import dataclass, field
from difflib import SequenceMatcher

from django.db.models import Q
from fastapi import HTTPException

from apps.assessments.models import AssessmentMember
from apps.beneficiaries.models import Beneficiary
from apps.orphans import shield

from .continuing import Fit, fit
from .names import person_key, text_key

_SIMILAR_RATIO = 0.85
WAITING = (AssessmentMember.Match.REVIEW, AssessmentMember.Match.UNCLEAR)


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
    """Whether the row waits for a decision as this reader sees it. An unclear row waits for everyone. Of the rows under
    review, someone who is told no links sees only one with a candidate they may see: any other (the person left the
    register, or the only candidate is a hidden child) looks settled to them, as a row linked to a hidden child does."""
    if member.match_status == AssessmentMember.Match.UNCLEAR:
        return True
    if member.match_status != AssessmentMember.Match.REVIEW:
        return False
    return links or any(value not in hidden for value in member.candidate_ids or [])


def shown_link(member: AssessmentMember, links: bool, hidden: set[str]) -> tuple:
    """(beneficiary id, match status) of a roster row for a reader; `hidden` from `hidden_children`. (None, None): not
    told."""
    waits = AssessmentMember.Match.REVIEW if under_review(member, links, hidden) else None
    return (member.beneficiary_id, waits or member.match_status) if links else (None, waits)


def shown_candidates(member: AssessmentMember, links: bool, hidden: set[str], sees_children: bool) -> list[str]:
    """Ids of the people a row may be, for this reader. On a settled row a candidate is kept only for people who see the
    children: it is, or once was, a child with a file. On an unclear row whoever is told no links gets none: a missing
    one would point at a hidden child."""
    told = under_review(member, links, hidden) and (links or member.match_status == AssessmentMember.Match.REVIEW)
    return [value for value in member.candidate_ids or [] if value not in hidden] if sees_children or told else []


def _years_agree(a, b, slack: int = 0) -> bool:
    return a is None or b is None or abs(a - b) <= slack


@dataclass
class _Known:
    """Someone a row may be: a person of the household (`person`), or one who is on its rosters and is gone, removed
    from the register or moved to another household. `names`: (given, family, birth year, gender) as the register and
    the rosters write them; `perhaps`: as rows that were never decided write whoever they are about."""

    id: str
    person: Beneficiary | None = None
    names: list[tuple] = field(default_factory=list)
    perhaps: list[tuple] = field(default_factory=list)

    @property
    def years(self) -> set[int]:
        return {name[2] for name in self.names if name[2]}


@dataclass
class Outcome:
    """What becomes of a row. `status` "create": the caller makes the person."""

    status: str
    person: Beneficiary | None = None
    candidates: list[str] = field(default_factory=list)
    former_id: str | None = None


CREATE = "create"


def _name_of(row: dict) -> tuple:
    return row["given_name"], row.get("family_name", ""), row.get("birth_year"), row.get("gender", "")


def _written(member: AssessmentMember) -> tuple:
    return member.given_name, member.family_name, member.birth_year, member.gender


def _dated(names: list[tuple], years: set[int]) -> list[tuple]:
    """Names written without a birth year, given every year known for the person: left open, such a name would fit a
    namesake born in any year. Where nobody wrote a year it stays open."""
    return [
        (given, family, known, gender)
        for given, family, year, gender in names
        for known in ([year] if year or not years else sorted(years))
    ]


def _same_text(a: tuple, b: tuple) -> bool:
    """The same name and birth year."""
    same_name = a[:2] == b[:2] or (person_key(*a[:2]) == person_key(*b[:2]) != "")
    return same_name and a[2] == b[2]


def _fit(row: dict, someone: _Known) -> Fit:
    return max((fit(row, *name) for name in someone.names), default=Fit.OTHER)


def _exact(row: dict, people: list[_Known]) -> list[_Known]:
    given, family, year, _gender = _name_of(row)
    key = person_key(given, family)
    return [
        one
        for one in people
        if key and any(person_key(*name[:2]) == key and _years_agree(year, name[2]) for name in one.names)
    ]


def _similar(row: dict, people: list[_Known]) -> list[_Known]:
    given, family, year, _gender = _name_of(row)
    key, given_key = person_key(given, family), text_key(given)

    def like(name: tuple) -> bool:
        if given_key and text_key(name[0]) == given_key and _years_agree(year, name[2], slack=1):
            return True
        other = person_key(*name[:2])
        return bool(key and other) and SequenceMatcher(None, key, other).ratio() >= _SIMILAR_RATIO

    return [one for one in people if any(like(name) for name in (*one.names, *one.perhaps))]


class Matcher:
    """Matches a roster's rows against one household's current members (loaded once) and the people this roster
    created; for a saver who is told no links, also against everyone on an earlier roster of the household. `based_on`:
    the id of the version this roster is based on. Rows are matched in their order, by position."""

    def __init__(self, household, rows: list[dict], *, sees_children: bool, based_on=None):
        self.rows = rows
        self.household = household
        self.links = shows_links(household.charity, sees_children)
        on_rosters = list(
            AssessmentMember.objects.filter(assessment__household=household).order_by("assessment__version", "position")
        )
        gone = {m.beneficiary_id or m.former_id for m in on_rosters}
        found = list(
            Beneficiary.objects.filter(Q(household=household) | Q(id__in=gone), charity_id=household.charity_id)
        )
        years = _birth_years(found)
        self.unseen = hidden_children([m.id for m in found if m.household_id == household.id], sees_children)
        self.everyone: dict[str, _Known] = {}
        for m in found:
            one = self._someone(m.id)
            one.person = m if m.household_id == household.id else None
            one.names.append((m.first_name, m.last_name, years.get(m.id), m.gender))
        # The people of the rosters, when the saver is not told who they are.
        self.untold: set[str] = set()
        if not self.links:
            for member in on_rosters:
                self._remember_row(member)
        for one in self.everyone.values():
            one.names = _dated(one.names, one.years)
        self.earlier = [m for m in on_rosters if based_on and m.assessment_id == based_on]
        here = {key: one for key, one in self.everyone.items() if one.person is not None}
        # Whom a row may name; whom one names is theirs, whichever row comes first.
        self.by_id = {key: one.person for key, one in here.items() if key not in self.unseen}
        self.taken: set[str] = {
            str(row["beneficiary_id"]) for row in rows if str(row.get("beneficiary_id")) in self.by_id
        }
        self.pool = [one for key, one in self.everyone.items() if key in self.by_id or key in self.untold]
        self.hidden = [one for key, one in here.items() if key not in self.by_id and key not in self.untold]
        self.carried: dict[int, Outcome] = self._carry()

    def _someone(self, person_id) -> _Known:
        return self.everyone.setdefault(str(person_id), _Known(str(person_id)))

    def _remember_row(self, member: AssessmentMember) -> None:
        """Whom an earlier row is about, with the name it gives them."""
        about = self._about(member)
        for key in about or ([] if self._asked(member) else member.candidate_ids or []):
            one = self._someone(key)
            (one.names if about else one.perhaps).append(_written(member))
            self.untold.add(one.id)

    # ── the earlier version ──

    def _about(self, member: AssessmentMember) -> list[str]:
        """The person an earlier row was linked to, also one who is gone when the saver is not told so."""
        person_id = member.beneficiary_id or (None if self.links else member.former_id)
        return [str(person_id)] if person_id else []

    def _asked(self, member: AssessmentMember) -> bool:
        """The saver was asked about the earlier row, with the candidates named."""
        return member.match_status == AssessmentMember.Match.REVIEW and under_review(member, self.links, self.unseen)

    def _behind(self, member: AssessmentMember) -> list[_Known]:
        """Whom an earlier row was about, or may be about without the saver being told whom."""
        ids = self._about(member) or ([] if self._asked(member) else member.candidate_ids or [])
        return [self.everyone[key] for key in ids if key in self.everyone]

    def _carry(self) -> dict[int, Outcome]:
        """{position: what `match` answers} of the rows that continue an earlier one (module docstring)."""
        continued = self._continued()
        found = {}
        # Links first: what becomes of a waiting row depends on who is still free.
        for position in sorted(continued, key=lambda i: (not self._about(continued[i][0]), i)):
            outcome = self._outcome(self.rows[position], *continued[position])
            if outcome is not None:
                found[position] = outcome
        return found

    def _continued(self) -> dict[int, tuple]:
        """{position: (earlier row, fit)}; no earlier row is continued twice. A row written as before comes first,
        whatever it names, so that exchanged ids do no harm; then the row it names, then the only other one it fits."""
        free = {m.id: m for m in self.earlier}
        known = set(free)
        unshown = {m.id for m in self.earlier if not self.links or m.beneficiary_id is None}
        named = {i: row.get("previous_member_id") for i, row in enumerate(self.rows)}
        waiting = [i for i, row in enumerate(self.rows) if not row.get("beneficiary_id") and not row.get("create_new")]
        found: dict[int, tuple] = {}

        def pair(how: Fit, choose) -> None:
            for i in waiting:
                fitting = [] if i in found else choose(i)
                if len(fitting) == 1:
                    found[i] = (free.pop(fitting[0].id), how)

        def as_written(i, *, named_only: bool) -> list:
            rows = [m for m in free.values() if m.id == named[i] or (m.id in unshown and not named_only)]
            return [m for m in rows if _same_text(_name_of(self.rows[i]), _written(m))]

        def corrected(i, wanted: Fit, *, others: bool = False) -> list:
            if named[i] not in known:
                return []
            rows = [m for m in free.values() if (m.id in unshown if others else m.id == named[i])]
            return [m for m in rows if self._fit_row(self.rows[i], m) == wanted]

        pair(Fit.SAME, lambda i: as_written(i, named_only=True))
        pair(Fit.SAME, lambda i: as_written(i, named_only=False))
        pair(Fit.SAME, lambda i: corrected(i, Fit.SAME))
        pair(Fit.SAME, lambda i: corrected(i, Fit.SAME, others=True))
        pair(Fit.UNCLEAR, lambda i: corrected(i, Fit.UNCLEAR))
        return found

    def _fit_row(self, row: dict, member: AssessmentMember) -> Fit:
        """How the row fits an earlier one, as that was written or as whoever is behind it is written elsewhere."""
        behind = self._behind(member)
        exact = _exact(row, self.pool)
        if exact and not any(one in behind for one in exact):
            return Fit.OTHER  # somebody else of the household by name and year
        written = _dated([_written(member)], {year for one in behind for year in one.years})
        how = max([*(fit(row, *name) for name in written), *(_fit(row, one) for one in behind)])
        if how == Fit.OTHER and _similar(row, behind):
            return Fit.UNCLEAR  # close by the full name: any other row like it would wait too
        return how

    def _outcome(self, row: dict, member: AssessmentMember, how: Fit) -> Outcome | None:
        """What a row that continues `member` becomes; None: matched like any other."""
        unclear = AssessmentMember.Match.UNCLEAR
        about = self._about(member)
        candidates = [key for key in member.candidate_ids or [] if key in self.everyone]
        if how == Fit.UNCLEAR:
            return self._waits(unclear, row, [*about, *candidates])
        if about:
            one = self._someone(about[0])
            return None if one.id in self.taken else self._settled(one, row, candidates)
        as_written = _same_text(_name_of(row), _written(member))
        if self._asked(member):
            same_question = not self.links and candidates and as_written
            return self._waits(member.match_status, row, candidates) if same_question else None
        if member.match_status == unclear and not as_written:
            people = [self.everyone[key] for key in candidates if key not in self.taken]
            same = [one for one in people if _fit(row, one) == Fit.SAME]
            if len(same) == 1:
                return self._settled(same[0], row, [])
        return self._waits(member.match_status, row, candidates)

    def _settled(self, one: _Known, row: dict, candidates: list[str]) -> Outcome:
        """The link, with the hidden children the row may be for those who may see them. Nobody is made again for a
        person who is gone: the row waits for someone who is told so, and to others it looks like any settled row."""
        self.taken.add(one.id)
        hidden = [key for key in candidates if key in self.unseen and key != one.id]
        ids = list(dict.fromkeys([*hidden, *self._hidden_ids(row, linked=True)]))
        if one.person is None:
            return Outcome(AssessmentMember.Match.REVIEW, candidates=ids, former_id=one.id)
        return Outcome(AssessmentMember.Match.LINKED, one.person, ids)

    def _waits(self, status: str, row: dict, candidates: list[str]) -> Outcome:
        return Outcome(status, candidates=list(dict.fromkeys([*candidates, *self._hidden_ids(row, linked=False)])))

    # ── everybody of the household ──

    def remember(self, person: Beneficiary, row: dict) -> None:
        """A person this roster just created: a later row of the same roster that matches them waits."""
        one = self._someone(person.id)
        one.person = person
        one.names.append(_name_of(row))
        self.pool.append(one)
        self.taken.add(one.id)

    def match(self, position: int) -> Outcome:
        """What becomes of the row there. A hidden child who is on no earlier roster never changes the status or the
        person, only joins the ids."""
        row = self.rows[position]
        if position in self.carried:
            return self.carried[position]
        if row.get("beneficiary_id"):
            person = self.by_id.get(str(row["beneficiary_id"]))
            if person is None:
                raise HTTPException(status_code=400, detail="error.assessments.member_not_in_household")
            return Outcome(AssessmentMember.Match.LINKED, person, self._hidden_ids(row, linked=True))
        if row.get("create_new"):
            return Outcome(CREATE, candidates=self._hidden_ids(row, linked=False))
        free = [one for one in self.pool if one.id not in self.taken]
        exact = _exact(row, free)
        if len(exact) == 1:
            return self._settled(exact[0], row, [])
        candidates = exact or _similar(row, free)
        if not candidates:
            # Only people another row of this roster already took (or made) fit: the same person written twice
            # or a real namesake, a person decides.
            taken = [one for one in self.pool if one.id in self.taken]
            candidates = _exact(row, taken) or _similar(row, taken)
        if not candidates:
            return Outcome(CREATE, candidates=self._hidden_ids(row, linked=False))
        untold = any(one.id in self.untold for one in candidates)
        status = AssessmentMember.Match.UNCLEAR if untold else AssessmentMember.Match.REVIEW
        return self._waits(status, row, [one.id for one in candidates[:5]])

    def _hidden_ids(self, row: dict, *, linked: bool) -> list[str]:
        found = _exact(row, self.hidden)
        if not found and not linked:
            found = _similar(row, self.hidden)
        return [one.id for one in found[:5]]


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
