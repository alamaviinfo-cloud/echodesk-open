"""Starter definitions for a new survey, in Turkish, English and Arabic.

They are ordinary drafts once created: staff edit, remove or translate every question.
"""

import copy


def _t(tr: str, en: str, ar: str) -> dict:
    return {"tr": tr, "en": en, "ar": ar}


def _options(*rows: tuple[str, str, str, str]) -> list[dict]:
    return [{"value": value, "label": _t(tr, en, ar)} for value, tr, en, ar in rows]


def _q(key: str, kind: str, text: dict, **extra) -> dict:
    return {"key": key, "type": kind, "text": text, **extra}


def _section(key: str, title: dict, *questions: dict, show_if=None) -> dict:
    return {"key": key, "title": title, "description": {}, "show_if": show_if, "questions": list(questions)}


SATISFACTION_SCALE = _options(
    ("very_unsatisfied", "Hiç memnun değilim", "Very unsatisfied", "غير راضٍ إطلاقاً"),
    ("unsatisfied", "Memnun değilim", "Unsatisfied", "غير راضٍ"),
    ("neutral", "Kararsızım", "Neutral", "محايد"),
    ("satisfied", "Memnunum", "Satisfied", "راضٍ"),
    ("very_satisfied", "Çok memnunum", "Very satisfied", "راضٍ جداً"),
)

NEEDS_ASSESSMENT = {
    "sections": [
        _section(
            "s_household",
            _t("Hane", "Household", "الأسرة"),
            _q(
                "q_household_size",
                "number",
                _t("Hanede kaç kişi yaşıyor?", "How many people live in the household?", "كم عدد أفراد الأسرة؟"),
                required=True,
                min=1,
                max=50,
                integer=True,
            ),
            _q(
                "q_children",
                "number",
                _t("5 yaş altı çocuk sayısı", "Children under 5", "عدد الأطفال دون الخامسة"),
                min=0,
                max=30,
                integer=True,
            ),
            _q(
                "q_shelter",
                "single_choice",
                _t("Barınma durumu", "Shelter situation", "وضع المأوى"),
                required=True,
                options=_options(
                    ("house", "Ev", "House", "منزل"),
                    ("tent", "Çadır", "Tent", "خيمة"),
                    ("container", "Konteyner", "Container", "كرفان"),
                    ("damaged", "Hasarlı bina", "Damaged building", "مبنى متضرر"),
                    ("other", "Diğer", "Other", "أخرى"),
                ),
            ),
            _q("q_location", "gps", _t("Konum", "Location", "الموقع")),
        ),
        _section(
            "s_needs",
            _t("İhtiyaçlar", "Needs", "الاحتياجات"),
            _q(
                "q_needs",
                "multiple_choice",
                _t("Öncelikli ihtiyaçlar", "Priority needs", "الاحتياجات ذات الأولوية"),
                required=True,
                options=_options(
                    ("food", "Gıda", "Food", "غذاء"),
                    ("water", "Su", "Water", "مياه"),
                    ("shelter", "Barınma", "Shelter", "مأوى"),
                    ("health", "Sağlık", "Health", "صحة"),
                    ("hygiene", "Hijyen", "Hygiene", "نظافة"),
                    ("winter", "Kışlık", "Winter items", "مستلزمات الشتاء"),
                    ("cash", "Nakit", "Cash", "نقد"),
                ),
            ),
            _q(
                "q_health_need",
                "long_text",
                _t("Sağlık ihtiyacını kısaca yazın", "Describe the health need briefly", "صف الحاجة الصحية باختصار"),
                sensitive=True,
                show_if={"question": "q_needs", "op": "contains", "value": "health"},
            ),
            _q("q_notes", "long_text", _t("Notlar", "Notes", "ملاحظات")),
            _q("q_photo", "photo", _t("Fotoğraf (isteğe bağlı)", "Photo (optional)", "صورة (اختياري)")),
        ),
    ]
}

SATISFACTION = {
    "sections": [
        _section(
            "s_main",
            {},
            _q(
                "q_overall",
                "likert",
                _t(
                    "Aldığınız yardımdan ne kadar memnunsunuz?",
                    "How satisfied are you with the aid you received?",
                    "ما مدى رضاك عن المساعدة التي تلقيتها؟",
                ),
                required=True,
                options=SATISFACTION_SCALE,
            ),
            _q(
                "q_treated_respectfully",
                "yes_no",
                _t("Size saygılı davranıldı mı?", "Were you treated with respect?", "هل عوملت باحترام؟"),
                required=True,
            ),
            _q(
                "q_why",
                "long_text",
                _t("Neden memnun değilsiniz?", "Why are you not satisfied?", "لماذا أنت غير راضٍ؟"),
                show_if={"question": "q_overall", "op": "in", "value": ["very_unsatisfied", "unsatisfied"]},
            ),
            _q("q_suggestion", "long_text", _t("Önerileriniz", "Your suggestions", "اقتراحاتك")),
        )
    ]
}

PDM = {
    "sections": [
        _section(
            "s_received",
            _t("Teslim", "Receipt", "الاستلام"),
            _q(
                "q_received",
                "yes_no",
                _t(
                    "Yardım paketini teslim aldınız mı?", "Did you receive the aid package?", "هل استلمت حزمة المساعدة؟"
                ),
                required=True,
            ),
            _q(
                "q_complete",
                "yes_no",
                _t("Paket eksiksiz miydi?", "Was the package complete?", "هل كانت الحزمة كاملة؟"),
                show_if={"question": "q_received", "op": "equals", "value": True},
            ),
            _q(
                "q_used",
                "single_choice",
                _t("Yardımı nasıl kullandınız?", "How did you use the aid?", "كيف استخدمت المساعدة؟"),
                show_if={"question": "q_received", "op": "equals", "value": True},
                options=_options(
                    ("own_use", "Hanede kullandık", "Used in the household", "استخدمناها في الأسرة"),
                    ("shared", "Başkalarıyla paylaştık", "Shared with others", "شاركناها مع آخرين"),
                    ("sold", "Sattık / takas ettik", "Sold / exchanged", "بعناها / بادلناها"),
                ),
            ),
            _q(
                "q_rating",
                "rating",
                _t(
                    "Yardımın ihtiyacınızı karşılama derecesi",
                    "How well did the aid meet your needs?",
                    "إلى أي مدى لبّت المساعدة احتياجاتك؟",
                ),
                scale_min=1,
                scale_max=5,
            ),
            _q(
                "q_complaint", "long_text", _t("Şikâyet veya geri bildirim", "Complaint or feedback", "شكوى أو ملاحظات")
            ),
        )
    ]
}

STAFF = {
    "sections": [
        _section(
            "s_main",
            {},
            _q(
                "q_workload",
                "likert",
                _t("İş yükümü yönetilebilir buluyorum", "I find my workload manageable", "أجد عبء عملي قابلاً للإدارة"),
                required=True,
                options=_options(
                    ("strongly_disagree", "Kesinlikle katılmıyorum", "Strongly disagree", "لا أوافق بشدة"),
                    ("disagree", "Katılmıyorum", "Disagree", "لا أوافق"),
                    ("neutral", "Kararsızım", "Neutral", "محايد"),
                    ("agree", "Katılıyorum", "Agree", "أوافق"),
                    ("strongly_agree", "Kesinlikle katılıyorum", "Strongly agree", "أوافق بشدة"),
                ),
            ),
            _q(
                "q_support",
                "rating",
                _t("Aldığım destek", "The support I get", "الدعم الذي أتلقاه"),
                scale_min=1,
                scale_max=5,
            ),
            _q("q_suggestion", "long_text", _t("Önerileriniz", "Your suggestions", "اقتراحاتك")),
        )
    ]
}

BLANK = {"sections": [_section("s_1", {})]}

TEMPLATES = {
    "blank": BLANK,
    "needs_assessment": NEEDS_ASSESSMENT,
    "satisfaction": SATISFACTION,
    "pdm": PDM,
    "staff": STAFF,
}


def starter(template: str) -> dict:
    return copy.deepcopy(TEMPLATES.get(template) or BLANK)
