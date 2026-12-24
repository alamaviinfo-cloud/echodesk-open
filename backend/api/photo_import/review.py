"""Checking a draft and approving it.

Validation is the importers' own dry run (`api/orphans/photo_rows.py`, `api/assessments/photo_rows.py`; the document
checks below mirror the documents service), plus two rules of its own: every "unsure" field, also an empty one that could
not be read, is confirmed, filled in or left empty by a person, and a value the person can no longer see blocks the approval.

Approval writes nothing new by itself: list → the orphan table import (an `OrphanImport` batch, the status rule,
rollback), form → the assessment table import (an `AssessmentImport` batch, the round's code), document → the
documents service (`update_sync` + `attach_sync`) and the file's own update service. The approver's permissions decide
what is written.
"""

import io
from datetime import date

from django.utils import timezone
from fastapi import HTTPException

from api.assessments import photo_rows as form_rows
from api.orphans import photo_rows as list_rows
from api.table_import.values import match_choice, parse_date
from apps.orphans import choices as orphan_choices
from apps.orphans.models import OrphanFile, OrphanIdentity

from . import fields as catalog
from .access import Caller

UNSURE_LEFT = "error.photo_import.unsure_left"
FIX_ERRORS_FIRST = "error.photo_import.fix_errors_first"
BLOCKING_WARNINGS = frozenset({"already_imported"})


def visible_values(group: dict, sight: catalog.Sight, doc_type: str = "") -> dict[str, str]:
    allowed = {f.key for f in catalog.fields_for(group["kind"], sight, doc_type)}
    return {f["key"]: f["value"] for f in group["fields"] if f["value"] and f["key"] in allowed}


def unread(field: dict) -> bool:
    """Something is written there that could not be read: no value, whether or not a person has settled it."""
    return bool(field["unsure"]) and not field["value"]


def _empty() -> dict:
    return {"errors": [], "warnings": [], "duplicate": None}


def _own_checks(group: dict, sight: catalog.Sight, doc_type: str) -> dict:
    result = _empty()
    for f in group["fields"]:
        definition = catalog.definition(group["kind"], f["key"])
        open_question = f["unsure"] and not f["confirmed"]
        if not f["value"] and not open_question:
            continue
        if f["value"] and (definition is None or not sight.sees(definition)):
            result["errors"].append({"field": f["key"], "code": "permission_lost"})
        elif open_question:
            result["errors"].append({"field": f["key"], "code": "unsure_unconfirmed"})
    return result


# ── list mode ──


def _validate_list(charity, caller: Caller, draft, sight, out: dict) -> None:
    pairs = [(g, visible_values(g, sight)) for g in draft.groups if g["kind"] == "child"]
    rows = [values for _, values in pairs]
    for index, problems in list_rows.own_problems(rows).items():
        out["groups"][pairs[index][0]["id"]]["errors"] += problems
    if not any(rows):
        out["draft"]["errors"].append({"field": "", "code": "nothing_to_import"})
        return
    preview = list_rows.preview(charity, caller.orphan_access, rows)
    by_row = {list_rows.FIRST_ROW + index: group["id"] for index, (group, _) in enumerate(pairs)}
    for row in preview["rows"]:
        group_id = by_row.get(row["row"])
        if group_id is None:
            continue
        target = out["groups"][group_id]
        target["errors"] += row["errors"]
        target["warnings"] += row["warnings"]
        if row.get("existing_household"):  # the written code is a household in the records: the child joins it
            target["warnings"].append({"field": "household_ref", "code": "existing_household"})
        if row["duplicate"]:
            duplicate = {"source": row["duplicate"]["source"], "by": row["duplicate"]["by"]}
            if "row" in row["duplicate"]:
                duplicate["group_id"] = by_row.get(row["duplicate"]["row"])
            target["duplicate"] = duplicate


# ── form mode ──


def _form_parts(draft, sight) -> tuple[dict | None, dict[str, str], list[tuple[dict, dict[str, str]]]]:
    household_group = next((g for g in draft.groups if g["kind"] == "household"), None)
    household = visible_values(household_group, sight) if household_group else {}
    members = [(g, visible_values(g, sight)) for g in draft.groups if g["kind"] == "member"]
    return household_group, household, members


def _round_exists(charity, draft) -> bool:
    from apps.assessments.models import AssessmentRound

    return bool(draft.round_id) and AssessmentRound.objects.filter(charity=charity, id=draft.round_id).exists()


def _validate_form(charity, caller: Caller, draft, sight, out: dict) -> None:
    household_group, household, members = _form_parts(draft, sight)
    if not _round_exists(charity, draft):
        out["draft"]["errors"].append({"field": "round_id", "code": "round_missing"})
        return
    ref = form_rows.household_ref(household, draft.id)
    preview = form_rows.preview(
        charity, caller.assessment_viewer(), draft.round_id, household, [values for _, values in members], ref
    )
    by_row = {form_rows.HOUSEHOLD_ROW: household_group["id"] if household_group else None}
    by_row |= {form_rows.FIRST_MEMBER_ROW + index: group["id"] for index, (group, _) in enumerate(members)}
    for entry in preview["households"]:
        for level in ("errors", "warnings"):
            for problem in entry[level]:
                group_id = by_row.get(problem.get("row")) or by_row[form_rows.HOUSEHOLD_ROW]
                field = problem.get("field", "")
                code = problem["code"]
                if level == "warnings" and code in BLOCKING_WARNINGS:
                    level_out = "errors"
                else:
                    level_out = level
                bucket = out["groups"][group_id][level_out] if group_id else out["draft"][level_out]
                bucket.append({"field": field, "code": code})


# ── document mode ──

_ID_LENGTH = OrphanIdentity._meta.get_field("id_number").max_length
_GRADE_LENGTH = OrphanFile._meta.get_field("grade").max_length
_SCHOOL_TYPES = list_rows.importing.CHOICES["school_type"]


def document_values(values: dict[str, str], today: date) -> tuple[dict, list[dict]]:
    """Parsed document values and the problems found, by the documents' and files' own rules."""
    parsed: dict = {}
    problems: list[dict] = []
    for key in ("issued_on", "valid_until", "date_of_death", "date_of_birth"):
        if not values.get(key):
            continue
        try:
            value = parse_date(values[key], today=today)
        except ValueError:
            problems.append({"field": key, "code": "invalid_date"})
            continue
        if key != "valid_until" and value and value > today:
            problems.append({"field": key, "code": "future_date"})
            continue
        parsed[key] = value
    if parsed.get("issued_on") and parsed.get("valid_until") and parsed["valid_until"] < parsed["issued_on"]:
        problems.append({"field": "valid_until", "code": "invalid_dates"})
    if values.get("parent"):
        if values["parent"] in catalog.PARENTS:
            parsed["parent"] = values["parent"]
        else:
            problems.append({"field": "parent", "code": "invalid_choice"})
    if parsed.get("date_of_death") and not parsed.get("parent"):
        problems.append({"field": "parent", "code": "required"})
    if values.get("school_type"):
        try:
            parsed["school_type"] = match_choice(values["school_type"], _SCHOOL_TYPES)
        except ValueError:
            problems.append({"field": "school_type", "code": "invalid_choice"})
    for key, limit in (("id_number", _ID_LENGTH), ("grade", _GRADE_LENGTH)):
        if values.get(key):
            if len(values[key]) > limit:
                problems.append({"field": key, "code": "too_long"})
            else:
                parsed[key] = values[key]
    return parsed, problems


def _validate_document(charity, caller: Caller, draft, sight, out: dict) -> None:
    from api.orphans.common import charity_today

    group = next((g for g in draft.groups if g["kind"] == "document"), None)
    if group is None:
        return
    _, problems = document_values(visible_values(group, sight, draft.doc_type), charity_today(charity))
    out["groups"][group["id"]]["errors"] += problems
    # A page unlike the chosen type is already a draft note (`doc_type_mismatch` warning). Replacing the file's
    # existing document of this type is said; replacing it with a page unlike the type is refused.
    if _replaces_document(draft):
        out["draft"]["warnings"].append({"field": "", "code": "replaces_document"})
        if draft.matches_type is False:
            out["draft"]["errors"].append({"field": "", "code": "doc_type_mismatch"})


def _replaces_document(draft) -> bool:
    from apps.orphans.models import OrphanDocument

    rows = OrphanDocument.objects.filter(orphan_id=draft.orphan_id, doc_type=draft.doc_type)
    return rows.exclude(file="").exists()


# ── the whole draft ──

VALIDATORS = {"list": _validate_list, "form": _validate_form, "document": _validate_document}


def validate(charity, caller: Caller, draft) -> dict:
    """{"groups": {id: {errors, warnings, duplicate}}, "draft": {errors, warnings}} — nothing is written."""
    sight = caller.sight(draft.mode)
    out = {
        "groups": {g["id"]: _own_checks(g, sight, draft.doc_type) for g in draft.groups},
        "draft": {"errors": [], "warnings": list(draft.notes or [])},
    }
    VALIDATORS[draft.mode](charity, caller, draft, sight, out)
    return out


def unsure_left(draft) -> int:
    return sum(1 for g in draft.groups for f in g["fields"] if f["unsure"] and not f["confirmed"])


def has_errors(validation: dict) -> bool:
    return bool(validation["draft"]["errors"]) or any(v["errors"] for v in validation["groups"].values())


def status_rule(mode: str) -> dict | None:
    """Every file a photographed list makes enters as a candidate: the program status is never read from a photo
    (`fields.PHOTO_EXCLUDED`), so the exception for `orphans.decide` holders (keeping a legacy table's status) never
    applies here and the decision is taken on the file's own screen."""
    if mode != "list":
        return None
    return {"enters_as": "candidate", "keeps_status": False}


# ── approval ──


def ensure_approvable(draft) -> None:
    if unsure_left(draft):
        raise HTTPException(status_code=409, detail=UNSURE_LEFT)


def write_list(charity, caller: Caller, draft, on_duplicate: str) -> dict:
    sight = caller.sight("list")
    rows = [visible_values(g, sight) for g in draft.groups if g["kind"] == "child"]
    result = list_rows.commit(
        charity, caller.user, caller.orphan_access, [r for r in rows if r], on_duplicate=on_duplicate
    )
    return {
        "kind": "orphan_import",
        "import_id": str(result["import_id"]) if result.get("import_id") else None,
        "created": result["created"],
        "skipped": result["skipped"],
        "failed": result["failed"],
        "rows": result["rows"],
    }


def write_form(charity, caller: Caller, draft) -> dict:
    sight = caller.sight("form")
    _, household, members = _form_parts(draft, sight)
    ref = form_rows.household_ref(household, draft.id)
    result = form_rows.commit(
        charity, caller.user, caller.assessment_viewer(), draft.round_id, household, [v for _, v in members], ref
    )
    summary = result["summary"]
    return {
        "kind": "assessment_import",
        "import_id": str(result["import_id"]) if result.get("import_id") else None,
        "created": summary.get("created", 0),
        "skipped": summary.get("skipped", 0),
        "failed": summary.get("failed", 0),
        "rows": result["households"],
    }


def _document_upload(draft) -> dict:
    """The draft's pages as the document's file: one page as its JPEG, several as one PDF (the pages as sent)."""
    from PIL import Image

    pages = list(draft.pages.order_by("number"))
    contents = []
    for page in pages:
        with page.file.open("rb") as handle:
            contents.append(handle.read())
    if len(contents) == 1:
        return {"filename": "document.jpg", "content": contents[0], "content_type": "image/jpeg"}
    frames = [Image.open(io.BytesIO(data)).convert("RGB") for data in contents]
    buffer = io.BytesIO()
    frames[0].save(buffer, format="PDF", save_all=True, append_images=frames[1:])
    return {"filename": "document.pdf", "content": buffer.getvalue(), "content_type": "application/pdf"}


def _file_changes(doc_type: str, parsed: dict) -> dict:
    data: dict = {}
    if doc_type == orphan_choices.DocumentType.DEATH_CERTIFICATE and parsed.get("parent"):
        parent = parsed["parent"]
        data[f"{parent}_status"] = orphan_choices.ParentStatus.DECEASED
        data[f"{parent}_evidence"] = orphan_choices.Evidence.DOCUMENT
        if parsed.get("date_of_death"):
            data[f"{parent}_status_date"] = parsed["date_of_death"]
    if parsed.get("date_of_birth"):
        data["child"] = {"date_of_birth": parsed["date_of_birth"]}
    if parsed.get("id_number"):
        data["identity"] = {"id_number": parsed["id_number"]}
    if parsed.get("school_type"):
        data["school_type"] = parsed["school_type"]
    if parsed.get("grade"):
        data["grade"] = parsed["grade"]
    if parsed.get("school_type") or parsed.get("grade"):
        data["attends_school"] = True
    return data


def write_document(charity, caller: Caller, draft) -> dict:
    from api.orphans import documents, files
    from api.orphans.common import charity_today

    access = caller.orphan_access
    group = next(g for g in draft.groups if g["kind"] == "document")
    parsed, problems = document_values(
        visible_values(group, caller.sight("document"), draft.doc_type), charity_today(charity)
    )
    if problems:
        raise HTTPException(status_code=422, detail=FIX_ERRORS_FIRST)
    changes = _file_changes(draft.doc_type, parsed)
    if changes:
        files.update_sync(charity, caller.user, access, draft.orphan_id, changes)
    dates = {key: parsed[key] for key in ("issued_on", "valid_until") if key in parsed}
    # A new file: an earlier verification was of the old one.
    data = {**dates, "present": True, "verified": False}
    documents.update_sync(charity, caller.user, access, draft.orphan_id, draft.doc_type, data)
    # Last, once nothing can refuse any more: a rollback would leave the stored bytes behind with no row.
    documents.attach_sync(charity, caller.user, access, draft.orphan_id, draft.doc_type, _document_upload(draft))
    return {"kind": "document", "orphan_id": str(draft.orphan_id), "doc_type": draft.doc_type, "created": 1}


def stored_result(result: dict) -> dict:
    """What the draft keeps of an approval: no names, no rows."""
    keep = ("kind", "import_id", "created", "skipped", "failed", "orphan_id", "doc_type")
    return {key: result[key] for key in keep if key in result} | {"approved_at": timezone.now().isoformat()}
