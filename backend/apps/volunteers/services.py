"""Status computation for volunteers + default volunteer-role catalog seeding.

Status engine: auto-computes Active/Inactive/Risk based on the volunteer's type
threshold and last completed task. UNDER_REVIEW and LEAVED are sticky
(manual transitions only). APPLIED, APPROVED, REJECTED remain valid legacy
states; once the volunteer has been approved (approved_at is set) and is not
Leaved, the dynamic computation kicks in.

Catalog seeding: `seed_default_volunteer_roles(charity)` creates the system
roles (Driver, Translator, etc.) that volunteers can be tagged with.
"""

from __future__ import annotations

from datetime import datetime

from django.db import transaction
from django.utils import timezone

from .models import Volunteer, VolunteerRole, VolunteerStatusLog

DEFAULT_VOLUNTEER_ROLES = [
    {"slug": "driver", "name": "Driver", "icon": "car", "color": "amber", "sort_order": 0},
    {"slug": "translator", "name": "Translator", "icon": "languages", "color": "sky", "sort_order": 1},
    {"slug": "event-helper", "name": "Event Helper", "icon": "calendar-days", "color": "violet", "sort_order": 2},
    {"slug": "photographer", "name": "Photographer / Videographer", "icon": "camera", "color": "rose", "sort_order": 3},
    {"slug": "cook", "name": "Cook / Food Prep", "icon": "chef-hat", "color": "orange", "sort_order": 4},
    {"slug": "tutor", "name": "Tutor / Mentor", "icon": "graduation-cap", "color": "emerald", "sort_order": 5},
    {"slug": "it-support", "name": "IT Support", "icon": "laptop", "color": "indigo", "sort_order": 6},
    {"slug": "distributor", "name": "Aid Distributor", "icon": "package", "color": "teal", "sort_order": 7},
    {"slug": "childcare", "name": "Childcare", "icon": "baby", "color": "cyan", "sort_order": 8},
    {"slug": "general-helper", "name": "General Helper", "icon": "hand", "color": "slate", "sort_order": 9},
]


def seed_default_volunteer_roles(charity) -> int:
    """Idempotent — create the default volunteer-role catalog for a charity."""
    created = 0
    with transaction.atomic():
        for spec in DEFAULT_VOLUNTEER_ROLES:
            _, was_created = VolunteerRole.objects.get_or_create(
                charity=charity,
                slug=spec["slug"],
                defaults={
                    "name": spec["name"],
                    "icon": spec["icon"],
                    "color": spec["color"],
                    "sort_order": spec["sort_order"],
                    "is_system": True,
                },
            )
            if was_created:
                created += 1
    return created


# Days of inactivity beyond which a volunteer is considered Inactive.
# project_based / event_based: None means "treat 'has an open task' as active".
TYPE_THRESHOLD_DAYS: dict[str, int | None] = {
    Volunteer.VolunteerType.CONTINUOUS: 30,
    Volunteer.VolunteerType.SEASONAL: 365,
    Volunteer.VolunteerType.PROJECT_BASED: None,
    Volunteer.VolunteerType.EVENT_BASED: None,
}

# Days of inactivity beyond which a volunteer becomes Risk (regardless of type).
RISK_THRESHOLD_DAYS = 90


def _days_since(value: datetime | None, now: datetime) -> int | None:
    if not value:
        return None
    return (now - value).days


# The note of a log row nobody wrote: `recompute_and_save` changed the status. Such a row names no person either.
AUTOMATIC_NOTE = "automatic"


def is_automatic(log: VolunteerStatusLog) -> bool:
    return log.changed_by_id is None and log.note == AUTOMATIC_NOTE


def compute_status(volunteer: Volunteer, *, now: datetime | None = None) -> str:
    """Return what the volunteer's status *should* be, given activity + type.

    Pure function — does not mutate or save. Caller persists via recompute_and_save.

    Sticky statuses (returned as-is):
      - LEAVED: manual, terminal until reactivation.
      - APPLIED / UNDER_REVIEW: pending coordinator action.
      - REJECTED: terminal.
    Dynamic statuses (auto, when approved):
      - ACTIVE  — engagement within the type's threshold.
      - INACTIVE — no engagement within the threshold, but within 90 days.
      - RISK    — no engagement for 90+ days.
    """
    now = now or timezone.now()
    Status = Volunteer.Status

    # Sticky.
    if volunteer.status in (Status.LEAVED, Status.APPLIED, Status.UNDER_REVIEW, Status.REJECTED):
        return volunteer.status

    # Approved-but-no-activity-tracked yet → use approved_at as the reference.
    reference = volunteer.last_activity_at or volunteer.approved_at
    days_inactive = _days_since(reference, now)

    if days_inactive is None:
        # Approved but no reference timestamp — treat as inactive (no engagement yet).
        return Status.INACTIVE

    # Risk takes priority over Inactive.
    if days_inactive >= RISK_THRESHOLD_DAYS:
        return Status.RISK

    threshold = TYPE_THRESHOLD_DAYS.get(volunteer.volunteer_type)

    if threshold is None:
        # project_based / event_based: look for an open task.
        has_ongoing = volunteer.task_assignments.filter(task__is_completed=False).exists()
        return Status.ACTIVE if has_ongoing else Status.INACTIVE

    return Status.ACTIVE if days_inactive < threshold else Status.INACTIVE


def recompute_and_save(volunteer: Volunteer, *, now: datetime | None = None) -> Volunteer:
    """Compute the status and persist if changed. Returns the (possibly mutated) volunteer."""
    new_status = compute_status(volunteer, now=now)
    if new_status != volunteer.status:
        with transaction.atomic():
            VolunteerStatusLog.objects.create(
                volunteer=volunteer, from_status=volunteer.status, to_status=new_status, note=AUTOMATIC_NOTE
            )
            volunteer.status = new_status
            # `updated_at` stays: everyone reads it, and a new time beside an unchanged "inactive" would tell the risk.
            volunteer.save(update_fields=["status"])
    return volunteer


def mark_task_activity(volunteer: Volunteer, *, when: datetime | None = None) -> Volunteer:
    """Stamp activity from a completed task (never backwards) and recompute the status."""
    when = when or timezone.now()
    if not volunteer.last_activity_at or volunteer.last_activity_at < when:
        volunteer.last_activity_at = when
        volunteer.save(update_fields=["last_activity_at", "updated_at"])
    return recompute_and_save(volunteer)
