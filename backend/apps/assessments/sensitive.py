"""Sensitivity of every assessment field and the narrow permission that opens it.

- NORMAL: the team with `assessments.view` sees it.
- SENSITIVE: only with `assessments.view_sensitive` (head of household, roster, income, other aid,
  the assessor's observation, the visit's GPS point and signature).
- SPECIAL (special-category data): three groups, each behind its own narrow permission (`SPECIAL_GROUPS`):
  identity (migration and legal status, `assessments.view_identity`), health (incl. the Washington Group functions,
  `assessments.view_health`) and protection (the concern flag, `assessments.view_protection`). Every opening of a
  record with any of them is written to `AssessmentAccessLog` with the groups opened (never their values). The Admin
  role template leaves the three out (`apps/rbac/services.py`); the owner holds them. Identity and health values need
  recorded consent; the protection concern does not (`groups_needing_consent`).

Neither sensitive nor special values are ever written to the change history (`apps/history/registry.py`), and
exports leave them out unless the person holds `assessments.export_sensitive` and gives a reason (logged); a special
group's columns join only for its readers. The document number is masked even for identity readers; the full number
only through a logged reveal (`assessments.view_identity`).
"""

SENSITIVE_FIELDS = (
    "head_full_name",
    "head_gender",
    "head_birth_year",
    "head_marital_status",
    "head_relation_to_children",
    "income_sources",
    "working_members",
    "monthly_income_band",
    "has_debt",
    "other_aid",
    "other_aid_note",
    "observation",
    "latitude",
    "longitude",
    "gps_accuracy",
    "consent_signature",
)

# group → fields: the one table of special-category groups (migration and legal status → identity).
# A group's permission is `assessments.view_<group>`.
SPECIAL_GROUPS: dict[str, tuple[str, ...]] = {
    "identity": (
        "origin_country",
        "origin_region",
        "left_origin_on",
        "arrived_on",
        "legal_status",
        "document_type",
        "document_number",
    ),
    "health": (
        "chronic_illness",
        "healthcare_access",
        "regular_medication",
        "wg_seeing",
        "wg_hearing",
        "wg_walking",
        "wg_remembering",
        "wg_self_care",
        "wg_communicating",
    ),
    "protection": ("protection_concern",),
}
SPECIAL_PERMISSIONS = {group: f"assessments.view_{group}" for group in SPECIAL_GROUPS}
SPECIAL_FIELDS = tuple(name for fields in SPECIAL_GROUPS.values() for name in fields)
# The protection concern is recorded without the family's consent: a worker must be able to note a
# worry about a child even when the family refuses. Only this group; who reads it stays `assessments.view_protection`.
CONSENT_FREE_GROUPS = frozenset({"protection"})
# "Prefer not to say" shares nothing: it is no special value (no consent needed for it).
_NOT_SHARED = "prefer_not_to_say"

# The roster (names, birth years, relations) is sensitive as a whole.
MEMBER_SENSITIVE_FIELDS = (
    "given_name",
    "family_name",
    "birth_year",
    "gender",
    "relation",
    "school_work",
    "vocational_field",
)

# Never in the change history at all (values of both levels, plus the idempotency key and the legacy code: another
# system's reference may carry a name).
HISTORY_EXCLUDED = (*SENSITIVE_FIELDS, *SPECIAL_FIELDS, "client_uuid", "legacy_code")


def level_of(field: str) -> str:
    """The field's level: "normal", "sensitive" or its special group's name."""
    for group, fields in SPECIAL_GROUPS.items():
        if field in fields:
            return group
    if field in SENSITIVE_FIELDS:
        return "sensitive"
    return "normal"


def special_groups_given(data: dict) -> list[str]:
    """The special groups `data` (an assessment payload) holds a value of: anything but blank ("", None, False, [])
    and "prefer_not_to_say"."""

    def given(value) -> bool:
        if isinstance(value, str):
            return value.strip() not in ("", _NOT_SHARED)
        return value not in (None, False) and value != []

    return [group for group, fields in SPECIAL_GROUPS.items() if any(given(data.get(name)) for name in fields)]


def groups_needing_consent(data: dict) -> list[str]:
    """The special groups of `data` whose values need recorded (explicit) consent: all but the
    protection concern (`CONSENT_FREE_GROUPS`)."""
    return [group for group in special_groups_given(data) if group not in CONSENT_FREE_GROUPS]


def mask_document(number: str) -> str:
    number = (number or "").strip()
    if not number:
        return ""
    return "•" * max(len(number) - 2, 2) + number[-2:] if len(number) > 4 else "••••"
