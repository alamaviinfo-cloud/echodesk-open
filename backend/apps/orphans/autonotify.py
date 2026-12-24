"""Automatic notifications of the orphan module.

Staff only, e-mail by default, texts with the file number and a date — never a name, a class or a reason.
The protection kind tells its officers only that "there is an item in the protection track" (no number, no type)
and its rows are visible to nobody in the send log (`view_permission=""`).

Record kinds and rules:
- `orphans.file` — `visit_due` (before the next visit date, to the responsible worker), `visit_overdue` (after it,
  to the worker and the decide holders). A done visit moves the date, so the reminders follow it.
- `orphans.document` — `document_expiring` (before `valid_until`, to the worker and the decide holders).
- `orphans.decision` — `decision_waiting` (immediate, to the decide holders except the preparer) and
  `decision_still_waiting` (days after, while still pending).
- `orphans.task` — `task_opened` (immediate, urgent kinds: wellbeing 1, a "support cut" complaint),
  `task_due` (on the due day), `suspension_deadline` (before the three-month suspension decision date).
- `orphans.goal` — `goal_review` (the needs plan's review day).
- `orphans.protection` — `protection_new`, `protection_decision` (immediate, neutral) and `protection_follow_up`.
"""

from apps.autonotify.contracts import (
    IMMEDIATE,
    TRANSACTIONAL,
    Anchor,
    Audience,
    Deadline,
    Placeholder,
    RecordKind,
    RuleSpec,
    Template,
)

from . import notify_sources as src

DAY = 24 * 60
MODULE = "orphans"
PROGRAM = "orphans.program"

FILE = "orphans.file"
DOCUMENT = "orphans.document"
DECISION = "orphans.decision"
TASK = "orphans.task"
GOAL = "orphans.goal"
PROTECTION = "orphans.protection"


def _key(prefix: str, name: str) -> str:
    return f"autonotify.{prefix}.orphans_{name}"


def _texts(tr: tuple, en: tuple, ar: tuple) -> dict:
    return {"tr": Template(*tr), "en": Template(*en), "ar": Template(*ar)}


FILE_NUMBER = Placeholder("file", _key("placeholders", "file"), "Y-2026-0042")
DATE = Placeholder("date", _key("placeholders", "date"), {"tr": "15.01.2027", "en": "15 Jan 2027", "ar": "15/01/2027"})
NUMBERED = (FILE_NUMBER, DATE)


# ── Record kinds ──

FILE_KIND = RecordKind(
    key=FILE,
    label_key=_key("kinds", "file"),
    module=MODULE,
    load=src.load_files,
    anchors=(Anchor("next_visit", _key("anchors", "next_visit"), src.next_visit_at),),
    audiences=(
        Audience("worker", _key("audiences", "worker"), src.file_worker, staff=True),
        Audience("team", _key("audiences", "team"), src.file_team, staff=True),
    ),
    placeholders=NUMBERED,
    values=src.file_values,
    candidates=src.file_candidates,
    view_permission=PROGRAM,
    labels=src.file_labels,
    names=src.names,
)

DOCUMENT_KIND = RecordKind(
    key=DOCUMENT,
    label_key=_key("kinds", "document"),
    module=MODULE,
    load=src.load_documents,
    charity_id=lambda document: document.orphan.charity_id,
    anchors=(Anchor("valid_until", _key("anchors", "valid_until"), src.document_expires_at),),
    audiences=(
        Audience("worker", _key("audiences", "worker"), src.document_worker, staff=True),
        Audience("team", _key("audiences", "team"), src.document_team, staff=True),
    ),
    placeholders=NUMBERED,
    values=src.document_values,
    candidates=src.document_candidates,
    view_permission=PROGRAM,
    labels=src.document_labels,
    names=src.names,
)

DECISION_KIND = RecordKind(
    key=DECISION,
    label_key=_key("kinds", "decision"),
    module=MODULE,
    load=src.load_decisions,
    anchors=(Anchor("prepared", _key("anchors", "prepared"), src.decision_prepared_at),),
    audiences=(Audience("deciders", _key("audiences", "deciders"), src.decision_deciders, staff=True),),
    placeholders=NUMBERED,
    values=src.decision_values,
    candidates=src.decision_candidates,
    view_permission=PROGRAM,
    labels=src.decision_labels,
    names=src.names,
)

TASK_KIND = RecordKind(
    key=TASK,
    label_key=_key("kinds", "task"),
    module=MODULE,
    load=src.load_tasks,
    anchors=(
        Anchor("due", _key("anchors", "due"), src.task_due_at),
        Anchor("suspension_due", _key("anchors", "suspension_due"), src.suspension_due_at),
    ),
    audiences=(
        Audience("assignee", _key("audiences", "assignee"), src.task_assignee, staff=True),
        Audience("team", _key("audiences", "team"), src.task_team, staff=True),
    ),
    placeholders=NUMBERED,
    values=src.task_values,
    candidates=src.task_candidates,
    view_permission=PROGRAM,
    labels=src.task_labels,
    names=src.names,
)

GOAL_KIND = RecordKind(
    key=GOAL,
    label_key=_key("kinds", "goal"),
    module=MODULE,
    load=src.load_goals,
    anchors=(Anchor("review", _key("anchors", "review"), src.goal_review_at),),
    audiences=(Audience("responsible", _key("audiences", "responsible"), src.goal_responsible, staff=True),),
    placeholders=NUMBERED,
    values=src.goal_values,
    candidates=src.goal_candidates,
    view_permission=PROGRAM,
    labels=src.goal_labels,
    names=src.names,
)

# Sealed: no placeholders (nothing of the record goes into a text), no labels, nobody sees its send-log rows.
PROTECTION_KIND = RecordKind(
    key=PROTECTION,
    label_key=_key("kinds", "protection"),
    module=MODULE,
    load=src.load_concerns,
    anchors=(Anchor("follow_up", _key("anchors", "follow_up"), src.concern_follow_up_at),),
    audiences=(Audience("officers", _key("audiences", "officers"), src.protection_officers, staff=True),),
    values=src.concern_values,
    candidates=src.concern_candidates,
    view_permission="",
)

RECORD_KINDS = (FILE_KIND, DOCUMENT_KIND, DECISION_KIND, TASK_KIND, GOAL_KIND, PROTECTION_KIND)


# ── Built-in rules (staff notices: transactional, they wait out the night) ──


def _staff_rule(key: str, kind: str, audience: str, texts: dict, *, quiet_hours: bool = True, **timing) -> RuleSpec:
    return RuleSpec(
        key=f"orphans.{key}",
        record_kind=kind,
        label_key=_key("rules", key),
        description_key=_key("rules", f"{key}_help"),
        audience=audience,
        category=TRANSACTIONAL,
        quiet_hours=quiet_hours,
        details=False,
        templates=texts,
        **timing,
    )


VISIT_DUE = _staff_rule(
    "visit_due",
    FILE,
    "worker",
    _texts(
        (
            "Ev ziyareti yaklaşıyor: {file}",
            "Merhaba {first_name},\n\n{file} numaralı dosyanın ev ziyareti {date} tarihinde yapılmalı.\n\nZiyaret "
            "yapıldığında ya da yapılamadığında dosyaya kaydedebilirsiniz.",
        ),
        (
            "Home visit coming up: {file}",
            "Hello {first_name},\n\nThe home visit of file {file} is due on {date}.\n\nRecord it on the file once it is "
            "made, or if it could not be made.",
        ),
        (
            "زيارة منزلية قادمة: {file}",
            "مرحبًا {first_name}،\n\nموعد الزيارة المنزلية للملف {file} هو {date}.\n\nسجّل الزيارة في الملف بعد إجرائها أو "
            "إن تعذّر إجراؤها.",
        ),
    ),
    anchor="next_visit",
    offset_minutes=-7 * DAY,
    min_offset_minutes=-30 * DAY,
    max_offset_minutes=0,
)

VISIT_OVERDUE = _staff_rule(
    "visit_overdue",
    FILE,
    "team",
    _texts(
        (
            "Ev ziyareti gecikti: {file}",
            "Merhaba {first_name},\n\n{file} numaralı dosyanın {date} tarihli ev ziyareti henüz kaydedilmedi.",
        ),
        (
            "Home visit overdue: {file}",
            "Hello {first_name},\n\nThe home visit of file {file}, due on {date}, has not been recorded yet.",
        ),
        (
            "تأخرت الزيارة المنزلية: {file}",
            "مرحبًا {first_name}،\n\nلم تُسجَّل بعد الزيارة المنزلية للملف {file} التي كان موعدها {date}.",
        ),
    ),
    anchor="next_visit",
    offset_minutes=7 * DAY,
    min_offset_minutes=1 * DAY,
    max_offset_minutes=60 * DAY,
)

DOCUMENT_EXPIRING = _staff_rule(
    "document_expiring",
    DOCUMENT,
    "team",
    _texts(
        (
            "Belge süresi doluyor: {file}",
            "Merhaba {first_name},\n\n{file} numaralı dosyadaki bir belgenin geçerliliği {date} tarihinde bitiyor. "
            "Yenisini dosyaya ekleyebilirsiniz.",
        ),
        (
            "A document is expiring: {file}",
            "Hello {first_name},\n\nA document on file {file} is valid until {date}. You can add the new one to the file.",
        ),
        (
            "وثيقة توشك صلاحيتها على الانتهاء: {file}",
            "مرحبًا {first_name}،\n\nتنتهي صلاحية وثيقة في الملف {file} بتاريخ {date}. يمكنك إضافة الوثيقة الجديدة إلى الملف.",
        ),
    ),
    anchor="valid_until",
    offset_minutes=-30 * DAY,
    min_offset_minutes=-90 * DAY,
    max_offset_minutes=0,
)

DECISION_WAITING = _staff_rule(
    "decision_waiting",
    DECISION,
    "deciders",
    _texts(
        (
            "Karar bekleyen dosya: {file}",
            "Merhaba {first_name},\n\n{file} numaralı dosya için bir karar bekleniyor. Kararı hazırlayan kişi kendi "
            "kararını onaylayamaz; dosyayı açıp karar verebilirsiniz.",
        ),
        (
            "A file awaits a decision: {file}",
            "Hello {first_name},\n\nFile {file} awaits a decision. The person who prepared it cannot approve it; you can "
            "open the file and decide.",
        ),
        (
            "ملف بانتظار قرار: {file}",
            "مرحبًا {first_name}،\n\nالملف {file} بانتظار قرار. لا يمكن لمن أعدّ القرار أن يوافق عليه بنفسه؛ يمكنك فتح الملف "
            "واتخاذ القرار.",
        ),
    ),
    trigger=IMMEDIATE,
)

DECISION_STILL_WAITING = _staff_rule(
    "decision_still_waiting",
    DECISION,
    "deciders",
    _texts(
        (
            "Karar hâlâ bekliyor: {file}",
            "Merhaba {first_name},\n\n{file} numaralı dosya {date} tarihinden beri karar bekliyor.",
        ),
        (
            "Still awaiting a decision: {file}",
            "Hello {first_name},\n\nFile {file} has been awaiting a decision since {date}.",
        ),
        (
            "ما زال بانتظار قرار: {file}",
            "مرحبًا {first_name}،\n\nالملف {file} بانتظار قرار منذ {date}.",
        ),
    ),
    anchor="prepared",
    offset_minutes=3 * DAY,
    min_offset_minutes=1 * DAY,
    max_offset_minutes=30 * DAY,
)

TASK_OPENED = _staff_rule(
    "task_opened",
    TASK,
    "team",
    _texts(
        (
            "Acil görev: {file}",
            "Merhaba {first_name},\n\n{file} numaralı dosyada acil bir görev açıldı. Ayrıntılar dosyanın görevlerinde.",
        ),
        (
            "Urgent task: {file}",
            "Hello {first_name},\n\nAn urgent task was opened on file {file}. The details are in the file's tasks.",
        ),
        (
            "مهمة عاجلة: {file}",
            "مرحبًا {first_name}،\n\nفُتحت مهمة عاجلة في الملف {file}. التفاصيل في مهام الملف.",
        ),
    ),
    trigger=IMMEDIATE,
    quiet_hours=False,
)

TASK_DUE = _staff_rule(
    "task_due",
    TASK,
    "assignee",
    _texts(
        (
            "Görev bugün: {file}",
            "Merhaba {first_name},\n\n{file} numaralı dosyadaki bir görevin tarihi {date}.",
        ),
        (
            "Task due today: {file}",
            "Hello {first_name},\n\nA task on file {file} is due on {date}.",
        ),
        (
            "مهمة مستحقة اليوم: {file}",
            "مرحبًا {first_name}،\n\nموعد مهمة في الملف {file} هو {date}.",
        ),
    ),
    anchor="due",
    offset_minutes=0,
    min_offset_minutes=-14 * DAY,
    max_offset_minutes=7 * DAY,
)

SUSPENSION_DEADLINE = _staff_rule(
    "suspension_deadline",
    TASK,
    "team",
    _texts(
        (
            "Askı kararı yaklaşıyor: {file}",
            "Merhaba {first_name},\n\n{file} numaralı dosya askıda. Üç aylık süre {date} tarihinde doluyor: dosya ya "
            "yeniden etkinleşmeli ya da çıkış kararı verilmeli.",
        ),
        (
            "Suspension decision due: {file}",
            "Hello {first_name},\n\nFile {file} is suspended. The three months end on {date}: the file is either reinstated "
            "or exited by then.",
        ),
        (
            "قرار التعليق يقترب: {file}",
            "مرحبًا {first_name}،\n\nالملف {file} معلّق. تنتهي مدة الأشهر الثلاثة بتاريخ {date}: إما أن يُعاد تفعيل الملف أو "
            "يُتخذ قرار الخروج.",
        ),
    ),
    anchor="suspension_due",
    offset_minutes=-14 * DAY,
    min_offset_minutes=-30 * DAY,
    max_offset_minutes=0,
    latest=Deadline("suspension_due", DAY),
)

GOAL_REVIEW = _staff_rule(
    "goal_review",
    GOAL,
    "responsible",
    _texts(
        (
            "İhtiyaç planı gözden geçirme: {file}",
            "Merhaba {first_name},\n\n{file} için ihtiyaç planındaki bir hedefin gözden geçirme tarihi {date}.",
        ),
        (
            "Needs plan review: {file}",
            "Hello {first_name},\n\nA goal of the needs plan of {file} is due for review on {date}.",
        ),
        (
            "مراجعة خطة الاحتياجات: {file}",
            "مرحبًا {first_name}،\n\nموعد مراجعة أحد أهداف خطة الاحتياجات لـ {file} هو {date}.",
        ),
    ),
    anchor="review",
    offset_minutes=0,
    min_offset_minutes=-14 * DAY,
    max_offset_minutes=7 * DAY,
)

_NEUTRAL = _texts(
    (
        "Koruma takibinde yeni bir kayıt",
        "Merhaba {first_name},\n\nKoruma takibinde size ait yeni bir kayıt var. Ayrıntılar yalnızca koruma ekranında.",
    ),
    (
        "A new item in the protection track",
        "Hello {first_name},\n\nThere is a new item for you in the protection track. The details are on the protection screen "
        "only.",
    ),
    (
        "عنصر جديد في متابعة الحماية",
        "مرحبًا {first_name}،\n\nهناك عنصر جديد لك في متابعة الحماية. التفاصيل في شاشة الحماية فقط.",
    ),
)

PROTECTION_NEW = _staff_rule("protection_new", PROTECTION, "officers", _NEUTRAL, trigger=IMMEDIATE, quiet_hours=False)

PROTECTION_DECISION = _staff_rule(
    "protection_decision", PROTECTION, "officers", _NEUTRAL, trigger=IMMEDIATE, repeatable=True, quiet_hours=False
)

PROTECTION_FOLLOW_UP = _staff_rule(
    "protection_follow_up",
    PROTECTION,
    "officers",
    _texts(
        (
            "Koruma takibinde bugün bir takip var",
            "Merhaba {first_name},\n\nKoruma takibinde bugün takip bekleyen bir kayıt var. Ayrıntılar yalnızca koruma "
            "ekranında.",
        ),
        (
            "A protection follow-up is due today",
            "Hello {first_name},\n\nAn item in the protection track is due for follow-up today. The details are on the "
            "protection screen only.",
        ),
        (
            "متابعة حماية مستحقة اليوم",
            "مرحبًا {first_name}،\n\nهناك عنصر في متابعة الحماية يستحق المتابعة اليوم. التفاصيل في شاشة الحماية فقط.",
        ),
    ),
    anchor="follow_up",
    offset_minutes=0,
    min_offset_minutes=-7 * DAY,
    max_offset_minutes=7 * DAY,
)

RULES = (
    VISIT_DUE,
    VISIT_OVERDUE,
    DOCUMENT_EXPIRING,
    DECISION_WAITING,
    DECISION_STILL_WAITING,
    TASK_OPENED,
    TASK_DUE,
    SUSPENSION_DEADLINE,
    GOAL_REVIEW,
    PROTECTION_NEW,
    PROTECTION_DECISION,
    PROTECTION_FOLLOW_UP,
)
