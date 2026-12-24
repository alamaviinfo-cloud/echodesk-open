"""Volunteer fields hidden from people without `volunteers.view_sensitive`, and
never kept in the change history."""

from dataclasses import dataclass

VOLUNTEER_SENSITIVE_FIELDS = (
    "national_id_number",
    "allergies",
    "medical_conditions",
    "accessibility_needs",
    "dietary_restrictions",
    "notes_internal",
)


@dataclass(frozen=True)
class SensitiveView:
    """What of a volunteer's personal data one viewer may see. Owners see everything."""

    fields: bool  # VOLUNTEER_SENSITIVE_FIELDS: `volunteers.view_sensitive`
    date_of_birth: bool  # that, or `volunteers.verify_dob` (the date decides who is old enough)
    # Links to the volunteer's documents (ID copies, background checks, CVs): that, or
    # `volunteers.manage_documents` (`api.volunteers.files.DOCUMENT_READERS`).
    documents: bool = False
    # The real "risk" status: `volunteers.view_risk`; everyone else reads "inactive".
    risk: bool = False


def shown_status(status: str, sees_risk: bool) -> str:
    """The status as one viewer reads it: "risk" only with `volunteers.view_risk`, "inactive" for everyone else."""
    return "inactive" if status == "risk" and not sees_risk else status


def sensitive_view_sync(user, charity) -> SensitiveView:
    from apps.rbac.services import RBACService

    if RBACService.is_owner(user, charity):
        return SensitiveView(fields=True, date_of_birth=True, documents=True, risk=True)
    fields = RBACService.has_permission(user, charity, "volunteers.view_sensitive")
    return SensitiveView(
        fields=fields,
        date_of_birth=fields or RBACService.has_permission(user, charity, "volunteers.verify_dob"),
        documents=fields or RBACService.has_permission(user, charity, "volunteers.manage_documents"),
        risk=RBACService.has_permission(user, charity, "volunteers.view_risk"),
    )
