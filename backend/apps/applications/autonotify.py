"""Automatic notifications of volunteer applications.

Two record kinds (module `volunteers`, only applications of volunteer forms):
- `applications.form` — a volunteer form: the scope an organization may override the rules for (one form's texts).
- `applications.application` — one application: the applicant's receipt with the reference code, the reviewers' notice
  of a new application, the welcome when it is accepted, the reviewers' reminder for an
  application left unanswered for 7 days, and the documents staff asked for (at once, and an optional reminder 3 days
  later).

Immediate rules are fired by `api.applications.notices` from the services that make the change, inside their
transaction (the public link through `api.applications.public`, staff decisions through
`api.applications.review`). The data callables live in `apps.applications.notify_sources`.
"""

from apps.applications import notify_sources as src
from apps.autonotify.contracts import (
    IMMEDIATE,
    REMINDER,
    TRANSACTIONAL,
    Anchor,
    Audience,
    LinkButton,
    Placeholder,
    RecordKind,
    RuleSpec,
    Template,
)

DAY = 24 * 60

FORM = "applications.form"
APPLICATION = "applications.application"


def _key(prefix: str, name: str) -> str:
    return f"autonotify.{prefix}.applications_{name}"


# ── Placeholders ──

FORM_PLACEHOLDER = Placeholder(
    "form",
    _key("placeholders", "form"),
    {"tr": "Gönüllü başvuru formu", "en": "Volunteer application form", "ar": "استمارة طلب التطوع"},
)
APPLICATION_PLACEHOLDERS = (
    FORM_PLACEHOLDER,
    Placeholder("reference_code", _key("placeholders", "reference_code"), "K7M2-Q9XA"),
    Placeholder(
        "applied_on", _key("placeholders", "applied_on"), {"en": "19 Nov 2026", "tr": "19.11.2026", "ar": "19/11/2026"}
    ),
    Placeholder("waiting_days", _key("placeholders", "waiting_days"), "7"),
    Placeholder(
        "missing_documents",
        _key("placeholders", "missing_documents"),
        {
            "tr": "Kimlik kartınızın fotokopisi",
            "en": "A copy of your identity card",
            "ar": "نسخة من بطاقة هويتكم",
        },
    ),
)


# ── Record kinds ──

FORM_KIND = RecordKind(
    key=FORM,
    label_key="autonotify.kinds.applications_form",
    module="volunteers",
    load=src.load_forms,
    audiences=(Audience("reviewers", _key("audiences", "reviewers"), src.form_reviewers, staff=True),),
    placeholders=(FORM_PLACEHOLDER,),
    values=src.form_values,
    links=src.form_links,
    view_permission="volunteers.view",
    labels=src.form_titles,
)

APPLICATION_KIND = RecordKind(
    key=APPLICATION,
    label_key="autonotify.kinds.applications_application",
    module="volunteers",
    load=src.load_applications,
    anchors=(
        Anchor("received", _key("anchors", "received"), src.received_at),
        Anchor("documents_requested", _key("anchors", "documents_requested"), src.documents_requested_at),
    ),
    audiences=(
        Audience("applicant", _key("audiences", "applicant"), src.applicant),
        Audience("awaiting_documents", _key("audiences", "awaiting_documents"), src.awaiting_documents),
        Audience("reviewers", _key("audiences", "reviewers"), src.reviewers, staff=True),
        Audience("reviewers_waiting", _key("audiences", "reviewers_waiting"), src.reviewers_waiting, staff=True),
    ),
    placeholders=APPLICATION_PLACEHOLDERS,
    values=src.application_values,
    links=src.application_links,
    details=src.application_details,
    sample_details=src.sample_details,
    candidates=src.application_candidates,
    scopes=src.scopes,
    scope_kinds=(FORM,),
    view_permission="volunteers.view",
    labels=src.application_codes,
    names=src.applicant_names,
)

RECORD_KINDS = (FORM_KIND, APPLICATION_KIND)


# ── Buttons ──


def _button(key: str, tr: str, en: str, ar: str, primary: bool = True) -> LinkButton:
    return LinkButton(key, {"tr": tr, "en": en, "ar": ar}, primary=primary)


STATUS = _button("status", "Başvuru durumu", "Application status", "حالة الطلب", primary=False)
OPEN_APPLICATION = _button("application", "Başvuruyu açın", "Open the application", "افتح الطلب")


def _texts(tr: tuple, en: tuple, ar: tuple) -> dict:
    return {"tr": Template(*tr), "en": Template(*en), "ar": Template(*ar)}


# ── Built-in rules ──

RECEIVED = RuleSpec(
    key="applications.received",
    record_kind=APPLICATION,
    label_key=_key("rules", "received"),
    description_key=_key("rules", "received_help"),
    audience="applicant",
    category=TRANSACTIONAL,
    trigger=IMMEDIATE,
    templates=_texts(
        (
            "Başvurunuz alındı: {form}",
            "Merhaba {first_name},\n\n{organization} için gönüllü başvurunuzu aldık. Başvuru kodunuz: {reference_code}\n\n"
            "Başvurunuzu inceleyip size dönüş yapacağız. Durumunu bu kod ve iletişim bilginizle aşağıdaki "
            "bağlantıdan görebilirsiniz.",
        ),
        (
            "Your application was received: {form}",
            "Hello {first_name},\n\nWe have received your volunteer application to {organization}. Your reference code: "
            "{reference_code}\n\nWe will review it and get back to you. You can check its status with this code and your "
            "contact details using the link below.",
        ),
        (
            "تم استلام طلبكم: {form}",
            "مرحبًا {first_name}،\n\nتلقينا طلب التطوع الخاص بكم لدى {organization}. رمز الطلب: {reference_code}\n\n"
            "سنراجع طلبكم ونعود إليكم. يمكنكم الاطلاع على حالته باستخدام هذا الرمز وبيانات الاتصال الخاصة بكم عبر "
            "الرابط أدناه.",
        ),
    ),
    links=(STATUS,),
)

NEW_APPLICATION = RuleSpec(
    key="applications.new_application",
    record_kind=APPLICATION,
    label_key=_key("rules", "new_application"),
    description_key=_key("rules", "new_application_help"),
    # Undecided only: a notice held overnight by quiet hours is dropped once someone decided meanwhile.
    audience="reviewers_waiting",
    category=TRANSACTIONAL,
    trigger=IMMEDIATE,
    # Staff are not woken for it: it waits for the morning.
    quiet_hours=True,
    templates=_texts(
        (
            "Yeni gönüllü başvurusu: {reference_code}",
            "Merhaba {first_name},\n\n{form} üzerinden yeni bir gönüllü başvurusu geldi (başvuru kodu {reference_code}).\n\n"
            "Başvuruyu aşağıdaki düğmeyle açıp onaylayabilir ya da reddedebilirsiniz.",
        ),
        (
            "New volunteer application: {reference_code}",
            "Hello {first_name},\n\nA new volunteer application came in through {form} (reference code {reference_code}).\n\n"
            "Open it with the button below to accept or decline it.",
        ),
        (
            "طلب تطوع جديد: {reference_code}",
            "مرحبًا {first_name}،\n\nوصل طلب تطوع جديد عبر {form} (رمز الطلب {reference_code}).\n\n"
            "افتحوا الطلب عبر الزر أدناه لقبوله أو رفضه.",
        ),
    ),
    links=(OPEN_APPLICATION,),
)

WELCOME = RuleSpec(
    key="applications.welcome",
    record_kind=APPLICATION,
    label_key=_key("rules", "welcome"),
    description_key=_key("rules", "welcome_help"),
    audience="applicant",
    category=TRANSACTIONAL,
    trigger=IMMEDIATE,
    templates=_texts(
        (
            "Hoş geldiniz: başvurunuz onaylandı",
            "Merhaba {first_name},\n\n{organization} gönüllü ekibine hoş geldiniz. Gönüllü başvurunuz onaylandı.\n\n"
            "Ekibimiz yapabileceğiniz çalışmalar için sizinle iletişime geçecek.",
        ),
        (
            "Welcome: your application was accepted",
            "Hello {first_name},\n\nWelcome to the {organization} volunteer team. Your volunteer application has been accepted.\n\n"
            "Our team will contact you about the work you can take part in.",
        ),
        (
            "أهلًا بكم: تم قبول طلبكم",
            "مرحبًا {first_name}،\n\nأهلًا بكم في فريق متطوعي {organization}. تم قبول طلب التطوع الخاص بكم.\n\n"
            "سيتواصل معكم فريقنا بشأن الأعمال التي يمكنكم المشاركة فيها.",
        ),
    ),
)

UNANSWERED = RuleSpec(
    key="applications.unanswered",
    record_kind=APPLICATION,
    label_key=_key("rules", "unanswered"),
    description_key=_key("rules", "unanswered_help"),
    audience="reviewers_waiting",
    category=TRANSACTIONAL,
    anchor="received",
    offset_minutes=7 * DAY,
    min_offset_minutes=DAY,
    max_offset_minutes=30 * DAY,
    quiet_hours=True,
    templates=_texts(
        (
            "Yanıt bekleyen gönüllü başvurusu: {reference_code}",
            "Merhaba {first_name},\n\n{applied_on} tarihinde {form} üzerinden gelen gönüllü başvurusu (kod "
            "{reference_code}) {waiting_days} gündür yanıt bekliyor.\n\nBaşvuruyu aşağıdaki düğmeyle açıp "
            "sonuçlandırabilirsiniz.",
        ),
        (
            "Volunteer application waiting for an answer: {reference_code}",
            "Hello {first_name},\n\nThe volunteer application that came in through {form} on {applied_on} (code "
            "{reference_code}) has been waiting for an answer for {waiting_days} days.\n\nOpen it with the button below "
            "to decide on it.",
        ),
        (
            "طلب تطوع بانتظار الرد: {reference_code}",
            "مرحبًا {first_name}،\n\nطلب التطوع الذي وصل عبر {form} بتاريخ {applied_on} (الرمز {reference_code}) "
            "ينتظر الرد منذ {waiting_days} يومًا.\n\nافتحوا الطلب عبر الزر أدناه لاتخاذ القرار بشأنه.",
        ),
    ),
    links=(OPEN_APPLICATION,),
)

DOCUMENTS_REQUESTED = RuleSpec(
    key="applications.documents_requested",
    record_kind=APPLICATION,
    label_key=_key("rules", "documents_requested"),
    description_key=_key("rules", "documents_requested_help"),
    audience="awaiting_documents",
    category=TRANSACTIONAL,
    trigger=IMMEDIATE,
    # One per request (`documents:<time>`): asking again later sends again.
    repeatable=True,
    templates=_texts(
        (
            "Başvurunuz için eksik belge",
            "Merhaba {first_name},\n\nGönüllü başvurunuzu (kod {reference_code}) değerlendirebilmemiz için şu belgelere "
            "ihtiyacımız var:\n\n{missing_documents}\n\nBelgeleri bu e-postayı yanıtlayarak ya da bizimle iletişime "
            "geçerek gönderebilirsiniz.",
        ),
        (
            "Documents missing from your application",
            "Hello {first_name},\n\nTo assess your volunteer application (code {reference_code}) we need the following:\n\n"
            "{missing_documents}\n\nYou can send them by replying to this e-mail or by contacting us.",
        ),
        (
            "مستندات ناقصة في طلبكم",
            "مرحبًا {first_name}،\n\nلكي نتمكن من تقييم طلب التطوع الخاص بكم (الرمز {reference_code}) نحتاج إلى ما يلي:\n\n"
            "{missing_documents}\n\nيمكنكم إرسالها بالرد على هذه الرسالة أو بالتواصل معنا.",
        ),
    ),
    links=(STATUS,),
)

DOCUMENTS_REMINDER = RuleSpec(
    key="applications.documents_reminder",
    record_kind=APPLICATION,
    label_key=_key("rules", "documents_reminder"),
    description_key=_key("rules", "documents_reminder_help"),
    audience="awaiting_documents",
    category=REMINDER,
    anchor="documents_requested",
    offset_minutes=3 * DAY,
    min_offset_minutes=DAY,
    max_offset_minutes=14 * DAY,
    # Optional: the organization turns it on.
    default_enabled=False,
    templates=_texts(
        (
            "Hatırlatma: başvurunuz için eksik belge",
            "Merhaba {first_name},\n\nGönüllü başvurunuz (kod {reference_code}) için istediğimiz belgeleri henüz alamadık:\n\n"
            "{missing_documents}\n\nBelgeleri bu e-postayı yanıtlayarak ya da bizimle iletişime geçerek "
            "gönderebilirsiniz. Gönderdiyseniz bu e-postayı dikkate almayın.",
        ),
        (
            "Reminder: documents missing from your application",
            "Hello {first_name},\n\nWe have not yet received what we asked for to assess your volunteer application (code "
            "{reference_code}):\n\n{missing_documents}\n\nYou can send it by replying to this e-mail or by contacting us. If "
            "you have already sent it, please ignore this e-mail.",
        ),
        (
            "تذكير: مستندات ناقصة في طلبكم",
            "مرحبًا {first_name}،\n\nلم نتلقَّ بعدُ ما طلبناه لتقييم طلب التطوع الخاص بكم (الرمز {reference_code}):\n\n"
            "{missing_documents}\n\nيمكنكم إرساله بالرد على هذه الرسالة أو بالتواصل معنا. إذا كنتم قد أرسلتموه "
            "فتجاهلوا هذه الرسالة.",
        ),
    ),
)

RULES = (RECEIVED, NEW_APPLICATION, WELCOME, UNANSWERED, DOCUMENTS_REQUESTED, DOCUMENTS_REMINDER)
