"""The fields a draft may hold, per group kind: exactly the importers' own fields, nothing more.

- `child` (list mode): the orphan table import's fields, identity fields only for `orphans.identity`;
- `household` / `member` (form mode): the assessment table import's fields, the sensitive level only for
  `assessments.view_sensitive` and each special-category group only for its own permission (migration and legal
  status: `assessments.view_identity`); the document number is never read (`PHOTO_EXCLUDED_FORM`);
- `document` (document mode): per document type, only what that file needs (a death certificate gives the date of
  death, never the parent's ID number).

A field the person may not see is never asked of the model, never shown and never sent back (minimal schemas).

The program status column of the list template is not read from photos (`PHOTO_EXCLUDED`): every file a photographed
list makes enters as a candidate and is decided on its own screen, whoever approves the draft. In document
mode, fields that change a file's standing (a parent's death, the child's date of birth or ID number) are always marked
"unsure" when read (`ALWAYS_CONFIRM`), whatever the model said, so a person confirms each one before approval.
"""

from dataclasses import dataclass

from api.assessments import import_fields as form_spec
from api.orphans import import_fields as list_spec
from api.orphans import importing as list_importing
from apps.assessments.sensitive import SPECIAL_GROUPS
from apps.orphans import choices as orphan_choices

KINDS = ("household", "member", "child", "document")
MODE_KINDS = {"form": ("household", "member"), "list": ("child",), "document": ("document",)}
# The one group every draft of the mode has (first), and the kind of its repeated rows.
SINGLE_KIND = {"form": "household", "document": "document"}
ROW_KIND = {"form": "member", "list": "child"}
# Template columns a photo never fills: a status is a decision, not a transcription.
PHOTO_EXCLUDED = frozenset({"status"})
# Form fields a photo never fills: the assessment masks the document number even for identity readers (the full number
# only through a logged reveal), so a draft could show it neither masked (nothing to compare with the paper) nor whole.
PHOTO_EXCLUDED_FORM = frozenset({"document_number"})
# Read values a person must confirm one by one, per mode, even when the model was sure of them.
ALWAYS_CONFIRM: dict[str, frozenset[str]] = {
    "document": frozenset({"parent", "date_of_death", "date_of_birth", "id_number"}),
}


@dataclass(frozen=True)
class FieldDef:
    key: str
    kind: str  # text | date | bool | int | decimal | choice | multi
    label: str
    choices: tuple[str, ...] | None = None
    # Who may see it: "" (everyone who may use the mode), "identity", "sensitive", or a special group's name.
    guard: str = ""

    @property
    def sensitive(self) -> bool:
        return bool(self.guard)

    def out(self) -> dict:
        return {"key": self.key, "type": self.kind, "choices": list(self.choices) if self.choices else None,
                "sensitive": self.sensitive}  # fmt: skip


# ── list mode (orphan files) ──


def _list_kind(key: str) -> tuple[str, tuple[str, ...] | None]:
    if key in list_importing.CHOICES:
        return "choice", tuple(dict.fromkeys(list_importing.CHOICES[key].values()))
    if key in list_importing.DATES:
        return "date", None
    if key in list_importing.BOOLS:
        return "bool", None
    return "text", None


def _list_fields() -> tuple[FieldDef, ...]:
    out = []
    for spec in list_spec.FIELDS:
        if spec.key in PHOTO_EXCLUDED:
            continue
        kind, choices = _list_kind(spec.key)
        guard = "identity" if spec.key in list_spec.SENSITIVE_KEYS else ""
        out.append(FieldDef(spec.key, kind, spec.synonyms[0], choices, guard))
    return tuple(out)


# ── form mode (household assessments) ──

_SPECIAL_OF = {name: group for group, names in SPECIAL_GROUPS.items() for name in names}


def _form_kind(key: str) -> tuple[str, tuple[str, ...] | None]:
    if key in form_spec.CHOICE_SETS:
        return ("multi" if key in form_spec.MULTI_KEYS else "choice"), tuple(form_spec.CHOICE_SETS[key])
    if key in form_spec.INT_FIELDS:
        return "int", None
    if key in form_spec.DATE_FIELDS:
        return "date", None
    if key in form_spec.BOOL_FIELDS:
        return "bool", None
    if key in form_spec.DECIMAL_FIELDS:
        return "decimal", None
    return "text", None


def _form_guard(key: str) -> str:
    if key in _SPECIAL_OF:
        return _SPECIAL_OF[key]
    return "sensitive" if key in form_spec.SENSITIVE_KEYS else ""


def _form_fields(member: bool) -> tuple[FieldDef, ...]:
    out = []
    for spec in form_spec.FIELDS:
        if (spec.key in form_spec.MEMBER_KEYS) != member or spec.key in PHOTO_EXCLUDED_FORM:
            continue
        kind, choices = _form_kind(spec.key)
        out.append(FieldDef(spec.key, kind, spec.synonyms[0], choices, _form_guard(spec.key)))
    return tuple(out)


# ── document mode ──

PARENTS = ("father", "mother")
DOCUMENT_FIELDS: dict[str, FieldDef] = {
    "issued_on": FieldDef("issued_on", "date", "date of the document"),
    "valid_until": FieldDef("valid_until", "date", "valid until"),
    "parent": FieldDef("parent", "choice", "the deceased parent (father / mother)", PARENTS),
    "date_of_death": FieldDef("date_of_death", "date", "date of death"),
    "date_of_birth": FieldDef("date_of_birth", "date", "the child's date of birth"),
    "id_number": FieldDef("id_number", "text", "the child's ID number", guard="identity"),
    "school_type": FieldDef("school_type", "choice", "school type", _list_kind("school_type")[1]),
    "grade": FieldDef("grade", "text", "grade"),
}
DOCUMENT_KEYS: dict[str, tuple[str, ...]] = {
    orphan_choices.DocumentType.DEATH_CERTIFICATE: ("issued_on", "parent", "date_of_death"),
    orphan_choices.DocumentType.BIRTH_CERTIFICATE: ("issued_on", "valid_until", "date_of_birth", "id_number"),
    orphan_choices.DocumentType.STUDENT_CERTIFICATE: ("issued_on", "valid_until", "school_type", "grade"),
    orphan_choices.DocumentType.REPORT_CARD: ("issued_on", "school_type", "grade"),
    orphan_choices.DocumentType.GUARDIANSHIP: ("issued_on", "valid_until"),
    orphan_choices.DocumentType.CAREGIVER_ID: ("issued_on", "valid_until"),
    orphan_choices.DocumentType.HEALTH_REPORT: ("issued_on", "valid_until"),
    orphan_choices.DocumentType.INCOME_PROOF: ("issued_on", "valid_until"),
    orphan_choices.DocumentType.BANK_ACCOUNT: ("issued_on",),
}
DOC_TYPES = tuple(DOCUMENT_KEYS)

CATALOG: dict[str, tuple[FieldDef, ...]] = {
    "child": _list_fields(),
    "household": _form_fields(member=False),
    "member": _form_fields(member=True),
    "document": tuple(DOCUMENT_FIELDS.values()),
}
BY_KEY: dict[str, dict[str, FieldDef]] = {kind: {f.key: f for f in defs} for kind, defs in CATALOG.items()}


@dataclass(frozen=True)
class Sight:
    """What one person may see of a draft's fields, read again at every request (and when the job runs)."""

    identity: bool = False
    sensitive: bool = False
    special: frozenset = frozenset()

    def sees(self, field: FieldDef) -> bool:
        if not field.guard:
            return True
        if field.guard == "identity":
            return self.identity
        if field.guard == "sensitive":
            return self.sensitive
        return field.guard in self.special


def fields_for(kind: str, sight: Sight, doc_type: str = "") -> tuple[FieldDef, ...]:
    """The fields of `kind` this person may see, in the importer's order."""
    if kind == "document":
        return tuple(
            DOCUMENT_FIELDS[key] for key in DOCUMENT_KEYS.get(doc_type, ()) if sight.sees(DOCUMENT_FIELDS[key])
        )
    return tuple(field for field in CATALOG[kind] if sight.sees(field))


def definition(kind: str, key: str) -> FieldDef | None:
    return BY_KEY.get(kind, {}).get(key)


def schema_out(mode: str, sight: Sight, doc_type: str = "") -> dict:
    return {kind: [f.out() for f in fields_for(kind, sight, doc_type)] for kind in MODE_KINDS[mode]}
