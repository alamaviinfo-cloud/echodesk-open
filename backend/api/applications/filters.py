"""Filters and the CSV export of the applications inbox.

Column filters (dates, form, status, language, documents asked for) run in the database. Answer filters
(gender, an area of interest, NGO experience, age) read the answers, which live in a JSON list: they need a form
kind with those questions (volunteer), are applied in Python over at most `ANSWER_SCAN_LIMIT` applications (newest
first), and follow the reader's rights — the age filter needs the right to see birth dates, so it can never be used
to learn one.
"""

import csv
import io
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from django.db.models import Q
from django.utils import timezone
from fastapi import HTTPException

from api.applications import serialize
from api.applications.access import KindAccess
from apps.applications import catalog
from apps.applications.models import ApplicationForm
from apps.autonotify.times import at_local, local
from apps.common.spreadsheet import safe_row
from apps.orphans import shield

ANSWER_SCAN_LIMIT = 5000
ANSWER_FILTERS = ("gender", "interest", "ngo_experience", "age_min", "age_max")


@dataclass(frozen=True)
class Filters:
    kind: str | None = None
    status: str | None = None
    form_id: object = None
    volunteer_id: object = None
    beneficiary_id: object = None
    q: str = ""
    submitted_from: date | None = None
    submitted_to: date | None = None
    language: str | None = None
    missing_documents: bool | None = None
    gender: str | None = None
    interest: str | None = None
    ngo_experience: bool | None = None
    age_min: int | None = None
    age_max: int | None = None

    @property
    def by_answers(self) -> bool:
        return any(getattr(self, key) not in (None, "") for key in ANSWER_FILTERS)


def _day_start(charity, day: date) -> datetime:
    return at_local(charity, day, time.min)


def queryset(charity, access: KindAccess, filters: Filters):
    """The applications the reader may see that pass the column filters (newest first)."""
    kinds = access.kinds("view")
    if filters.kind:
        access.require(filters.kind, "view")
        kinds = [filters.kind]
    if filters.by_answers:
        if filters.kind != ApplicationForm.Kind.VOLUNTEER:
            raise HTTPException(status_code=400, detail="error.applications.filter_needs_volunteer_kind")
        if (filters.age_min is not None or filters.age_max is not None) and not serialize.sees_birth_dates(
            access, filters.kind
        ):
            raise HTTPException(status_code=403, detail="error.auth.permission_denied")
    qs = serialize.submission_qs(charity).filter(kind__in=kinds)
    exact = {
        "status": filters.status,
        "form_id": filters.form_id,
        "volunteer_id": filters.volunteer_id,
        "beneficiary_id": filters.beneficiary_id,
        "language": filters.language,
    }
    qs = qs.filter(**{key: value for key, value in exact.items() if value})
    if filters.beneficiary_id and shield.hidden_child_ids([filters.beneficiary_id]):
        qs = qs.none()  # a child with an orphan file (apps/orphans/shield.py)
    if filters.submitted_from:
        qs = qs.filter(created_at__gte=_day_start(charity, filters.submitted_from))
    if filters.submitted_to:
        qs = qs.filter(created_at__lt=_day_start(charity, filters.submitted_to) + timedelta(days=1))
    if filters.missing_documents is True:
        qs = qs.exclude(missing_documents="")
    elif filters.missing_documents is False:
        qs = qs.filter(missing_documents="")
    if filters.q:
        term = filters.q.strip()
        qs = qs.filter(Q(applicant_name__icontains=term) | Q(reference_code__icontains=term.upper()))
    return qs


def _value(answers: list, key: str):
    for answer in answers or []:
        if answer.get("maps_to") == key:
            return answer.get("value")
    return None


def _age(born, today: date) -> int | None:
    try:
        day = born if isinstance(born, date) else date.fromisoformat(str(born))
    except TypeError, ValueError:
        return None
    return today.year - day.year - ((today.month, today.day) < (day.month, day.day))


def _passes(answers: list, filters: Filters, today: date) -> bool:
    if filters.gender and _value(answers, "gender") != filters.gender:
        return False
    if filters.interest:
        chosen = _value(answers, "interests")
        if not isinstance(chosen, list) or filters.interest not in chosen:
            return False
    if filters.ngo_experience is not None and _value(answers, "ngo_experience") is not filters.ngo_experience:
        return False
    if filters.age_min is not None or filters.age_max is not None:
        age = _age(_value(answers, "date_of_birth"), today)
        if age is None:
            return False
        if filters.age_min is not None and age < filters.age_min:
            return False
        if filters.age_max is not None and age > filters.age_max:
            return False
    return True


def matching_ids(qs, filters: Filters) -> list:
    """Ids of the applications passing the answer filters, newest first (at most `ANSWER_SCAN_LIMIT` scanned).
    Answers that live only on the record (`on_record`) count as not answered here."""
    today = timezone.localdate()
    rows = qs.order_by("-created_at").values_list("id", "answers")[:ANSWER_SCAN_LIMIT]
    return [pk for pk, answers in rows if _passes(answers, filters, today)]


def page(charity, access: KindAccess, filters: Filters, offset: int, limit: int) -> dict:
    qs = queryset(charity, access, filters)
    if filters.by_answers:
        ids = matching_ids(qs, filters)
        chosen = ids[offset : offset + limit]
        rows = {row.pk: row for row in serialize.submission_qs(charity).filter(id__in=chosen)}
        return {"count": len(ids), "results": [serialize.row(rows[pk], access) for pk in chosen if pk in rows]}
    return {
        "count": qs.count(),
        "results": [serialize.row(s, access) for s in qs.order_by("-created_at")[offset : offset + limit]],
    }


# ── CSV ──

CSV_HEADERS = {
    "tr": ("Başvuru kodu", "Tarih", "Durum", "Form", "Ad soyad", "E-posta", "Telefon", "Dil", "Eksik belge"),
    "en": ("Reference", "Date", "Status", "Form", "Name", "E-mail", "Phone", "Language", "Missing documents"),
    "ar": (
        "رمز الطلب",
        "التاريخ",
        "الحالة",
        "الاستمارة",
        "الاسم",
        "البريد الإلكتروني",
        "الهاتف",
        "اللغة",
        "مستندات ناقصة",
    ),
}
YES_NO = {"tr": ("Evet", "Hayır"), "en": ("Yes", "No"), "ar": ("نعم", "لا")}
CSV_LIMIT = 10000


def _cell(value, lang: str) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return YES_NO[lang][0 if value else 1]
    if isinstance(value, list):
        return ", ".join(_cell(item, lang) for item in value)
    text = str(value)
    return catalog.CHOICE_LABELS.get(text, {}).get(lang, text)


def csv_text(charity, access: KindAccess, filters: Filters, lang: str = "en") -> str:
    """The filtered applications as CSV (formula-safe cells): fixed columns, then one column per question in the
    order they first appear. Answers the reader may not see stay empty, as on the screen."""
    lang = lang if lang in CSV_HEADERS else "en"
    qs = queryset(charity, access, filters)
    if filters.by_answers:
        ids = matching_ids(qs, filters)[:CSV_LIMIT]
        by_id = {row.pk: row for row in serialize.submission_qs(charity).filter(id__in=ids)}
        rows = [by_id[pk] for pk in ids if pk in by_id]
    else:
        rows = list(qs.order_by("-created_at")[:CSV_LIMIT])
    details = [serialize.detail_answers(row, access) for row in rows]
    columns: dict[str, str] = {}
    for answers in details:
        for answer in answers:
            if answer.get("maps_to") not in ("first_name", "last_name", "email", "phone"):
                columns.setdefault(answer["field_id"], answer.get("label", ""))
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(safe_row([*CSV_HEADERS[lang], *columns.values()]))
    for row, answers in zip(rows, details, strict=True):
        email, phone, _hidden = serialize.contact_of(row, access)
        by_field = {answer["field_id"]: answer.get("value") for answer in answers}
        fixed = [
            row.reference_code,
            local(charity, row.created_at).strftime("%d.%m.%Y %H:%M"),
            row.status,
            row.form_title,
            row.applicant_name,
            email,
            phone,
            row.language,
            row.missing_documents,
        ]
        writer.writerow(safe_row([*fixed, *(_cell(by_field.get(field_id), lang) for field_id in columns)]))
    return buffer.getvalue()
