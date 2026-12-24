"""Response exports (CSV, XLSX) for `surveys.manage` holders, through `apps.common.spreadsheet` (formula injection:
a respondent's "=HYPERLINK(…)" stays text). Sensitive questions are columns only for `surveys.view_sensitive`.
Texts are in the survey's default language; values are option labels, not codes."""

import csv
import io

from apps.autonotify.times import local
from apps.common.spreadsheet import safe_row, save_workbook
from apps.orphans import shield
from apps.surveys.models import Survey

from .access import SurveyAccess
from .definition import MEDIA_TYPES, text_in
from .results import all_questions, check_filter_refs, filtered
from .serialize import RESPONSE_RELATIONS, user_name

WORDS = {
    "tr": {"yes": "Evet", "no": "Hayır", "photo": "fotoğraf", "signature": "imza"},
    "en": {"yes": "Yes", "no": "No", "photo": "photo", "signature": "signature"},
    "ar": {"yes": "نعم", "no": "لا", "photo": "صورة", "signature": "توقيع"},
}
HEADERS = {
    "tr": [
        "Yanıt",
        "Doldurulma",
        "Alınma",
        "Kanal",
        "Sürüm",
        "Dil",
        "Anketör",
        "Yanıtlayan",
        "Faydalanıcı",
        "Hane",
        "Yer",
        "Enlem",
        "Boylam",
    ],
    "en": [
        "Response",
        "Filled",
        "Received",
        "Channel",
        "Version",
        "Language",
        "Collector",
        "Respondent",
        "Beneficiary",
        "Household",
        "Location",
        "Latitude",
        "Longitude",
    ],
    "ar": [
        "الإجابة",
        "تاريخ التعبئة",
        "تاريخ الاستلام",
        "القناة",
        "النسخة",
        "اللغة",
        "جامع البيانات",
        "المجيب",
        "المستفيد",
        "الأسرة",
        "الموقع",
        "خط العرض",
        "خط الطول",
    ],
}
MAX_ROWS = 50_000


def _value(question: dict, value, language: str, default_language: str):
    if value is None or value == "" or value == []:
        return ""
    words = WORDS.get(language, WORDS["en"])
    labels = {o["value"]: text_in(o["label"], language, default_language) or o["value"] for o in question["options"]}
    kind = question["type"]
    if kind == "yes_no":
        return words["yes"] if value is True else words["no"]
    if kind == "multiple_choice" and isinstance(value, list):
        return "; ".join(labels.get(item, item) for item in value)
    if kind in ("single_choice", "dropdown", "likert"):
        return labels.get(value, value)
    if kind == "gps" and isinstance(value, dict):
        return f"{value.get('lat')}, {value.get('lng')}"
    if kind in MEDIA_TYPES:
        return words[kind]
    return value


def _header(question: dict, language: str) -> str:
    """The question's text (any language when the default one is missing) and its key, which stays across versions."""
    texts = question["text"] or {}
    text = text_in(texts, language, language) or next(iter(texts.values()), "")
    return f"{text} [{question['key']}]" if text else question["key"]


def _rows(charity, survey: Survey, access: SurveyAccess, filters: dict):
    language = survey.default_language
    questions = [q for _, q, _ in all_questions(survey) if access.sees_sensitive or not q["sensitive"]]
    named = access.sees_beneficiaries
    header = HEADERS.get(language, HEADERS["en"]) + [_header(q, language) for q in questions]
    yield header
    # The rows need the version's number only, never its (large) definition.
    qs = (
        filtered(charity, survey, filters)
        .select_related(*RESPONSE_RELATIONS)
        .defer("version__definition")
        .order_by("submitted_at")
    )
    for response in qs[:MAX_ROWS].iterator(chunk_size=1000):
        answers = {**(response.answers or {}), **((response.sensitive_answers or {}) if access.sees_sensitive else {})}
        yield [
            str(response.id),
            local(charity, response.submitted_at).strftime("%Y-%m-%d %H:%M"),
            local(charity, response.received_at).strftime("%Y-%m-%d %H:%M"),
            response.channel,
            response.version.number,
            response.language,
            user_name(response.collector),
            user_name(response.respondent),
            response.beneficiary.full_name
            if response.beneficiary and named and not shield.hides(response.beneficiary)
            else "",
            (response.household.head_name or response.household.code) if response.household and named else "",
            response.location_label,
            response.latitude if response.latitude is not None else "",
            response.longitude if response.longitude is not None else "",
            *(_value(q, answers.get(q["key"]), language, language) for q in questions),
        ]


def csv_bytes(charity, survey: Survey, access: SurveyAccess, filters: dict) -> bytes:
    check_filter_refs(charity, filters)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    for row in _rows(charity, survey, access, filters):
        writer.writerow(safe_row(row))
    # The BOM makes Excel read UTF-8 (Turkish and Arabic letters).
    return ("﻿" + buffer.getvalue()).encode("utf-8")


def xlsx_bytes(charity, survey: Survey, access: SurveyAccess, filters: dict) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font

    check_filter_refs(charity, filters)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Responses"
    if survey.default_language == "ar":
        sheet.sheet_view.rightToLeft = True
    for index, row in enumerate(_rows(charity, survey, access, filters)):
        sheet.append(row)
        if index == 0:
            for cell in sheet[1]:
                cell.font = Font(bold=True)
    buffer = io.BytesIO()
    save_workbook(workbook, buffer)
    return buffer.getvalue()


def filename(survey: Survey, extension: str) -> str:
    from django.utils.text import slugify

    title = text_in(survey.title, survey.default_language, survey.default_language)
    return f"survey-{slugify(title)[:40] or survey.id}.{extension}"
