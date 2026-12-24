"""The organization's orphan programme settings (sync services)."""

from datetime import date

from django.db import transaction

from apps.orphans import classify, codes, scoring

from .access import OrphanAccess
from .files import _refuse

FIELDS = (
    "intake_min_age",
    "intake_max_age",
    "exit_age",
    "exit_at_school_year_end",
    "school_year_end_month",
    "school_year_end_day",
    "fiqh_note",
    "visit_interval_months",
    "waiting_points_per_month",
    "waiting_points_max",
    "reassessment_interval_months",
)


def settings_out(row) -> dict:
    return {
        "accepted_classes": list(classify.accepted_classes(row)),
        "intake_min_age": row.intake_min_age,
        "intake_max_age": row.intake_max_age,
        "exit_age": row.exit_age,
        "exit_at_school_year_end": row.exit_at_school_year_end,
        "school_year_end_month": row.school_year_end_month,
        "school_year_end_day": row.school_year_end_day,
        "fiqh_age_limit": row.fiqh_age_limit,
        "fiqh_note": row.fiqh_note,
        "file_prefix": row.file_prefix,
        "visit_interval_months": row.visit_interval_months,
        "score_weights": scoring.weights_of(row),
        "waiting_points_per_month": row.waiting_points_per_month,
        "waiting_points_max": row.waiting_points_max,
        "reassessment_interval_months": row.reassessment_interval_months,
        "next_file_number": row.next_file_number,
        "updated_at": row.updated_at,
    }


def get_sync(charity, access: OrphanAccess) -> dict:
    if not (access.full_view or access.has("settings")):
        _refuse("error.orphans.forbidden", 403)
    return settings_out(codes.settings_for(charity))


def update_sync(charity, user, access: OrphanAccess, data: dict) -> dict:
    access.require("settings")
    with transaction.atomic():
        row = codes.locked_settings(charity)
        for name in FIELDS:
            if data.get(name) is not None:
                setattr(row, name, data[name].strip() if isinstance(data[name], str) else data[name])
        if data.get("accepted_classes") is not None:
            if not data["accepted_classes"]:
                _refuse("error.orphans.classes_required")
            row.accepted_classes = list(dict.fromkeys(data["accepted_classes"]))
        if data.get("file_prefix") is not None:
            prefix = data["file_prefix"].strip().upper()
            if not codes.FILE_PREFIX.match(prefix):
                _refuse("error.orphans.invalid_prefix")
            row.file_prefix = prefix
        if data.get("clear_fiqh_age_limit"):
            row.fiqh_age_limit = None
        elif data.get("fiqh_age_limit") is not None:
            row.fiqh_age_limit = data["fiqh_age_limit"]
        if row.intake_min_age > row.intake_max_age or row.exit_age <= row.intake_max_age:
            _refuse("error.orphans.invalid_age_range")
        try:
            # A leap year, so 29 February passes and 31 February / 31 June do not.
            date(2028, row.school_year_end_month, row.school_year_end_day)
        except ValueError:
            _refuse("error.orphans.invalid_school_year_end")
        rescore = False
        if data.get("score_weights") is not None:
            weights = {**scoring.weights_of(row), **data["score_weights"]}
            if sum(weights.values()) <= 0:
                _refuse("error.orphans.invalid_weights")
            rescore = weights != scoring.weights_of(row)
            row.score_weights = weights
        row.updated_by = user
        row.save()
        if rescore:
            # The stored base scores follow the new weights (waiting points are added when read).
            scoring.recompute_charity(charity)
    return settings_out(row)
