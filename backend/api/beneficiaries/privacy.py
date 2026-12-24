"""Sensitive beneficiary data: only `beneficiaries.view_sensitive` sees it.

Identity numbers, phone numbers, health/vulnerability data and case notes are
redacted from every read for people without the permission; redacted rows say
so (`sensitive_hidden`) so the UI can show "hidden" instead of an empty field.
"""

from asgiref.sync import sync_to_async
from fastapi import Depends, HTTPException

from api.dependencies import get_charity_from_path, get_current_user
from apps.beneficiaries.sensitive import BENEFICIARY_FIELDS, HOUSEHOLD_FIELDS
from apps.rbac.services import RBACService

SENSITIVE_PERMISSION = "beneficiaries.view_sensitive"


FEEDBACK_HANDLER_PERMISSION = "beneficiaries.feedback"


def sees_sensitive_sync(user, charity) -> bool:
    return RBACService.is_owner(user, charity) or RBACService.has_permission(user, charity, SENSITIVE_PERMISSION)


def handles_feedback_sync(user, charity) -> bool:
    return RBACService.is_owner(user, charity) or RBACService.has_any_permission(
        user, charity, [SENSITIVE_PERMISSION, FEEDBACK_HANDLER_PERMISSION]
    )


async def sensitive_access(charity=Depends(get_charity_from_path), user=Depends(get_current_user)) -> bool:
    """Route dependency: may the caller see sensitive beneficiary fields?"""
    return await sync_to_async(sees_sensitive_sync)(user, charity)


async def feedback_access(charity=Depends(get_charity_from_path), user=Depends(get_current_user)) -> bool:
    """Route dependency: may the caller see who complained and what sensitive complaints say?"""
    return await sync_to_async(handles_feedback_sync)(user, charity)


def redact_feedback(row: dict) -> dict:
    """Complainant contact always; what a sensitive complaint says, whom it is about and how it ended too."""
    redacted = {**row, "contact_name": "", "contact_phone": "", "sensitive_hidden": True}
    if row.get("is_sensitive"):
        redacted.update(
            subject="", message="", category="", resolution="",
            beneficiary_id=None, beneficiary_name="", household_id=None, household_code="",
        )  # fmt: skip
    elif row.get("beneficiary_id") is None:
        redacted["beneficiary_name"] = ""  # it was the complainant's own name
    return redacted


def feedback_page(page: dict, allowed: bool) -> dict:
    return page if allowed else {**page, "results": [redact_feedback(r) for r in page["results"]]}


SENSITIVE_WRITE_FORBIDDEN = "error.beneficiaries.sensitive_write_forbidden"


def refuse_hidden_writes(changes: dict, sensitive_fields: tuple[str, ...], allowed: bool) -> None:
    """An editor who cannot see a sensitive field may not change it either: a blind write could wipe or replace a
    value they were never shown. Creating a record is not covered: nothing hidden is overwritten there."""
    if not allowed and any(field in changes for field in sensitive_fields):
        raise HTTPException(status_code=403, detail=SENSITIVE_WRITE_FORBIDDEN)


def redact_beneficiary(row: dict) -> dict:
    redacted = {**row, **{field: "" for field in BENEFICIARY_FIELDS if field in row}, "sensitive_hidden": True}
    if "leaved_reason" in row:
        redacted["leaved_reason"] = ""  # free text, as the notes are
    if "possible_duplicate_ids" in row:
        redacted["possible_duplicate_ids"] = None  # it says whose ID number is the same
    return redacted


def redact_household(row: dict) -> dict:
    redacted = {**row, **{field: "" for field in HOUSEHOLD_FIELDS if field in row}, "sensitive_hidden": True}
    if "members" in row and row["members"] is not None:
        redacted["members"] = [redact_beneficiary(m) for m in row["members"]]
    return redacted


def beneficiary_page(page: dict, allowed: bool) -> dict:
    return page if allowed else {**page, "results": [redact_beneficiary(r) for r in page["results"]]}


def household_page(page: dict, allowed: bool) -> dict:
    return page if allowed else {**page, "results": [redact_household(r) for r in page["results"]]}
