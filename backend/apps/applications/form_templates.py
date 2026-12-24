"""Ready-made application forms: a form created from one starts with these questions and texts in
tr / en / ar and is then edited like any other form.

Questions that fill a card field use its catalog key; the others are custom questions with fixed options. The birth
date is a full, required date because it decides the 18-and-over rule. Forms already made from the template are data:
they never change with it. `{charity}` is filled with the organization's name when the form is made.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class TemplateField:
    maps_to: str
    field_type: str
    label: dict[str, str]
    required: bool = False
    help_text: dict[str, str] = field(default_factory=dict)
    # Canonical option values (what an answer holds, in English) and their labels per language.
    options: tuple[str, ...] = ()
    option_labels: dict[str, tuple[str, ...]] = field(default_factory=dict)
    # Custom questions only (a standard field follows the record's own rule).
    sensitive: bool = False


@dataclass(frozen=True)
class FormTemplate:
    key: str
    kind: str
    # {lang: {"title", "intro", "thank_you_text", "consent_text"}}
    texts: dict[str, dict[str, str]]
    fields: tuple[TemplateField, ...]


def _t(tr: str, en: str, ar: str) -> dict[str, str]:
    return {"tr": tr, "en": en, "ar": ar}


def _choice(
    field_type: str, label: dict, tr: tuple, en: tuple, ar: tuple, *, required: bool = False, **extra
) -> TemplateField:
    """A custom question with fixed options: the English labels are the answers' values in every language."""
    return TemplateField(
        "", field_type, label, required, options=en, option_labels={"tr": tr, "en": en, "ar": ar}, **extra
    )


EVENT_TYPES = (
    "Panels and talks",
    "Iftar and Ramadan events",
    "Charity bazaars and fundraising events",
    "Field distributions",
    "Children and youth events",
    "Women's gatherings",
    "Training and workshops",
    "Qurbani organisation",
    "Humanitarian aid programmes abroad",
    "Digital and remote volunteering",
    "Fairs and stands",
    "Other",
)
EVENT_TYPES_TR = (
    "Panel ve söyleşiler",
    "İftar ve Ramazan etkinlikleri",
    "Kermes ve bağış etkinlikleri",
    "Saha dağıtımları",
    "Çocuk ve gençlik etkinlikleri",
    "Kadın buluşmaları",
    "Eğitim ve atölyeler",
    "Kurban organizasyonu",
    "Yurt dışı insani yardım programları",
    "Dijital ve evden gönüllülük",
    "Fuar ve stantlar",
    "Diğer",
)

VOLUNTEER_STANDARD = FormTemplate(
    key="volunteer_standard",
    kind="volunteer",
    texts={
        "tr": {
            "title": "Gönüllü başvuru formu",
            "intro": "Gönüllü ekibimize katılmak için formu doldurun. Başvurunuzu inceleyip size dönüş yapacağız.",
            "thank_you_text": (
                "Başvurunuz için teşekkür ederiz. Ekibimiz başvurunuzu inceleyip en kısa sürede size dönecek."
            ),
            "consent_text": (
                "Aydınlatma metni: Bu formda paylaştığınız ad, "
                "iletişim, doğum tarihi, cinsiyet, yaşadığınız şehir ve uyruk bilgileriniz; okul, iş, dil, "
                "ehliyet ve beceri bilgileriniz; gönüllülük deneyiminiz, tercihleriniz ve "
                "uygun zamanlarınız; acil durumda aranacak kişinin adı ve telefonu ile fotoğraf ve video izniniz "
                "{charity} tarafından yalnızca gönüllü başvurunuzu değerlendirmek, sizinle iletişime geçmek ve "
                "gönüllü faaliyetlerini planlamak amacıyla işlenir. Doğum tarihiniz 18 yaş sınırını denetlemek ve "
                "gönüllü çalışmalarını planlamak için kullanılır. Acil durumda aranacak kişinin bilgileri yalnızca bir "
                "acil durumda kullanılır; bu bilgileri paylaşmadan önce o kişiyi bilgilendirmeniz gerekir. "
                "Başvurunuz reddedilirse doğum tarihi, cinsiyet ve okul ya da meslek bilgileriniz silinir. "
                "Bilgileriniz üçüncü kişilerle paylaşılmaz; yasal saklama süreleri sonunda silinir. Bilgilerinize "
                "erişme, düzeltilmesini veya silinmesini isteme haklarınız için kurumla iletişime geçebilirsiniz.\n\n"
                "Yukarıdaki metni okudum; kişisel verilerimin bu amaçlarla işlenmesine açık rıza veriyorum."
            ),
        },
        "en": {
            "title": "Volunteer application form",
            "intro": "Fill in the form to join our volunteer team. We will review your application and get back to you.",
            "thank_you_text": (
                "Thank you for your application. Our team will review it and get back to you as soon as possible."
            ),
            "consent_text": (
                "Privacy notice: the name, contact details, date "
                "of birth, gender, city and nationality; school, work, language, driving licence and skills "
                "details; volunteering experience, preferences and available times; the name "
                "and phone number of your emergency contact and your photo and video permission that you share in "
                "this form are processed by {charity} only to assess your volunteer application, to contact you and "
                "to plan volunteer work. Your date of birth is used to check the minimum age of 18 and to plan "
                "volunteer work. Your emergency contact's details are used only in an emergency; please tell that "
                "person before you share them. If your application is turned down, your date of birth, gender and "
                "school or occupation details are deleted. Your details are not shared with third parties and are "
                "deleted at the end of the legal retention periods. To access, correct or delete your details, please "
                "contact the organization.\n\n"
                "I have read the notice above and give my explicit consent to the processing of my personal data for "
                "these purposes."
            ),
        },
        "ar": {
            "title": "استمارة طلب التطوع",
            "intro": "املؤوا الاستمارة للانضمام إلى فريق المتطوعين لدينا. سنراجع طلبكم ونعود إليكم.",
            "thank_you_text": "شكرًا لكم على طلبكم. سيراجع فريقنا طلبكم ويعود إليكم في أقرب وقت ممكن.",
            "consent_text": (
                "إشعار الخصوصية: تعالج {charity} الاسم وبيانات "
                "الاتصال وتاريخ الميلاد والجنس والمدينة والجنسية، وبيانات الدراسة والعمل واللغات ورخصة "
                "القيادة والمهارات، وتجربة التطوع والتفضيلات والأوقات المناسبة، واسم "
                "ورقم هاتف الشخص الذي يُتصل به في حالات الطوارئ، وإذن التصوير بالصور والفيديو التي تشاركونها في "
                "هذه الاستمارة فقط لتقييم طلب التطوع الخاص بكم والتواصل معكم وتخطيط أعمال التطوع. يُستخدم تاريخ "
                "الميلاد للتحقق من الحد الأدنى للعمر وهو 18 عامًا ولتخطيط أعمال التطوع. تُستخدم بيانات شخص "
                "الطوارئ في حالات الطوارئ فقط، ويرجى إبلاغه قبل مشاركتها. إذا رُفض طلبكم يُحذف تاريخ ميلادكم "
                "وجنسكم وبيانات الدراسة أو المهنة. لا تُشارك بياناتكم مع أطراف ثالثة وتُحذف بانتهاء مدد الحفظ "
                "القانونية. للاطلاع على بياناتكم أو تصحيحها أو حذفها يرجى التواصل مع المؤسسة.\n\n"
                "قرأت الإشعار أعلاه وأوافق صراحةً على معالجة بياناتي الشخصية لهذه الأغراض."
            ),
        },
    },
    fields=(
        TemplateField("first_name", "text", _t("Adınız", "First name", "الاسم"), required=True),
        TemplateField("last_name", "text", _t("Soyadınız", "Last name", "اسم العائلة"), required=True),
        TemplateField("email", "email", _t("E-posta adresiniz", "E-mail address", "البريد الإلكتروني"), required=True),
        TemplateField(
            "phone",
            "phone",
            _t("Telefon numaranız (WhatsApp)", "Phone number (WhatsApp)", "رقم الهاتف (واتساب)"),
            required=True,
        ),
        TemplateField(
            "date_of_birth",
            "date",
            _t("Doğum tarihiniz", "Date of birth", "تاريخ الميلاد"),
            required=True,
            help_text=_t(
                "Gönüllülerimiz 18 yaşını doldurmuş olmalıdır.",
                "Our volunteers must be 18 or older.",
                "يجب أن يكون عمر المتطوعين 18 عامًا أو أكثر.",
            ),
        ),
        TemplateField(
            "gender", "select", _t("Cinsiyetiniz", "Gender", "الجنس"), required=True, options=("female", "male")
        ),
        TemplateField(
            "city",
            "text",
            _t("Yaşadığınız şehir ve ilçe", "City and district you live in", "المدينة والحي الذي تسكنون فيه"),
            required=True,
        ),
        TemplateField("nationality", "text", _t("Uyruğunuz", "Nationality", "الجنسية"), required=True),
        _choice(
            "select",
            _t("Şu anki durumunuz", "Your current status", "وضعكم الحالي"),
            ("Öğrenci", "Çalışıyor", "Çalışmıyor", "Emekli", "Diğer"),
            ("Student", "Employed", "Not working", "Retired", "Other"),
            ("طالب", "أعمل", "لا أعمل", "متقاعد", "آخر"),
            required=True,
        ),
        TemplateField(
            "occupation",
            "text",
            _t(
                "Okulunuz ve bölümünüz ya da mesleğiniz",
                "School and department, or occupation",
                "الجامعة والتخصص أو المهنة",
            ),
            required=True,
        ),
        TemplateField(
            "languages",
            "text",
            _t(
                "Bildiğiniz diller ve seviyeleri", "Languages you speak and your level", "اللغات التي تتقنونها ومستواكم"
            ),
            required=True,
            help_text=_t(
                "ör. Türkçe ana dil, İngilizce B2",
                "e.g. Turkish native, English B2",
                "مثال: التركية لغة أم، الإنجليزية B2",
            ),
        ),
        _choice(
            "select",
            _t("Daha önce gönüllülük yaptınız mı?", "Have you volunteered before?", "هل تطوعتم من قبل؟"),
            ("Hayır, ilk kez", "Evet, birkaç kez", "Evet, düzenli olarak"),
            ("No, this is my first time", "Yes, a few times", "Yes, regularly"),
            ("لا، هذه أول مرة", "نعم، بضع مرات", "نعم، بانتظام"),
            required=True,
        ),
        TemplateField(
            "previous_experience",
            "long_text",
            _t(
                "Evetse: hangi kuruluşta, ne yaptınız?",
                "If yes: with which organization, and what did you do?",
                "إذا كانت الإجابة نعم: مع أي جهة، وماذا فعلتم؟",
            ),
        ),
        TemplateField(
            "skills",
            "text",
            _t("Becerileriniz", "Your skills", "مهاراتكم"),
            required=True,
            help_text=_t(
                "Virgülle ayırın; ör. etkinlik organizasyonu, kayıt ve karşılama, sosyal medya, fotoğraf, video, "
                "grafik tasarım, çeviri, sunuculuk, yazı ve içerik, yemek ve ikram, çocuk etkinlikleri, lojistik, "
                "sağlık ve ilk yardım, psikososyal destek, bağış toplama",
                "Separate with commas; e.g. event organisation, registration and welcome, social media, photography, "
                "video, graphic design, translation, presenting, writing and content, catering, children's "
                "activities, logistics, health and first aid, psychosocial support, fundraising",
                "افصلوا بينها بفواصل، مثل: تنظيم الفعاليات، التسجيل والاستقبال، وسائل التواصل الاجتماعي، التصوير، "
                "الفيديو، التصميم الجرافيكي، الترجمة، التقديم، الكتابة والمحتوى، الطعام والضيافة، أنشطة الأطفال، "
                "اللوجستيات، الصحة والإسعافات الأولية، الدعم النفسي الاجتماعي، جمع التبرعات",
            ),
        ),
        _choice(
            "select",
            _t(
                "Ehliyetiniz ve aracınız var mı?",
                "Do you have a driving licence and a car?",
                "هل لديكم رخصة قيادة وسيارة؟",
            ),
            ("Ehliyetim var", "Ehliyetim ve aracım var", "Yok"),
            ("I have a licence", "I have a licence and a car", "Neither"),
            ("لدي رخصة قيادة", "لدي رخصة قيادة وسيارة", "لا"),
            required=True,
        ),
        TemplateField(
            "interests",
            "multi_select",
            _t(
                "Hangi etkinliklerde yer almak istersiniz?",
                "Which events would you like to take part in?",
                "في أي الفعاليات ترغبون بالمشاركة؟",
            ),
            required=True,
            options=EVENT_TYPES,
            option_labels={
                "tr": EVENT_TYPES_TR,
                "en": EVENT_TYPES,
                "ar": (
                    "الندوات والحوارات",
                    "فعاليات الإفطار ورمضان",
                    "البازارات وفعاليات جمع التبرعات",
                    "التوزيعات الميدانية",
                    "فعاليات الأطفال والشباب",
                    "لقاءات النساء",
                    "التدريب وورش العمل",
                    "تنظيم الأضاحي",
                    "برامج المساعدات الإنسانية في الخارج",
                    "التطوع الرقمي ومن المنزل",
                    "المعارض والأجنحة",
                    "آخر",
                ),
            },
        ),
        TemplateField(
            "interests_other",
            "text",
            _t("Diğer ise belirtin", "If other, please specify", "إذا اخترتم آخر، يرجى التحديد"),
        ),
        _choice(
            "multi_select",
            _t("Hangi rolde yer almak istersiniz?", "Which role would you like?", "ما الدور الذي تفضلونه؟"),
            ("Sahne arkası", "İnsanlarla birebir temas", "Ekip yönetmek", "Fark etmez"),
            ("Behind the scenes", "Working with people one to one", "Leading a team", "No preference"),
            ("خلف الكواليس", "التواصل المباشر مع الناس", "قيادة فريق", "لا فرق"),
            required=True,
        ),
        _choice(
            "select",
            _t("Ne sıklıkla gönüllülük yapabilirsiniz?", "How often can you volunteer?", "كم مرة يمكنكم التطوع؟"),
            ("Haftada bir", "Ayda 2–3 kez", "Ayda bir", "Sadece özel etkinliklerde"),
            ("Once a week", "2–3 times a month", "Once a month", "Only for special events"),
            ("مرة في الأسبوع", "2–3 مرات في الشهر", "مرة في الشهر", "في الفعاليات الخاصة فقط"),
            required=True,
        ),
        _choice(
            "multi_select",
            _t("Hangi zamanlar size uygun?", "When are you available?", "ما الأوقات المناسبة لكم؟"),
            ("Hafta içi gündüz", "Hafta içi akşam", "Cumartesi", "Pazar"),
            ("Weekday daytime", "Weekday evenings", "Saturday", "Sunday"),
            ("أيام الأسبوع نهارًا", "أيام الأسبوع مساءً", "السبت", "الأحد"),
            required=True,
        ),
        TemplateField(
            "emergency_contact_name",
            "text",
            _t(
                "Acil durumda aranacak kişinin adı",
                "Emergency contact's name",
                "اسم الشخص الذي يُتصل به في حالات الطوارئ",
            ),
            required=True,
        ),
        TemplateField(
            "emergency_contact_phone",
            "phone",
            _t(
                "Acil durumda aranacak kişinin telefonu",
                "Emergency contact's phone",
                "هاتف الشخص الذي يُتصل به في حالات الطوارئ",
            ),
            required=True,
        ),
        TemplateField(
            "photo_release",
            "yes_no",
            _t(
                "Etkinliklerde çekilen fotoğraf ve videolarda yer almanıza izin veriyor musunuz?",
                "Do you allow us to use photos and videos of you taken at events?",
                "هل تسمحون باستخدام الصور ومقاطع الفيديو التي تُلتقط لكم في الفعاليات؟",
            ),
            required=True,
        ),
    ),
)

TEMPLATES: dict[str, FormTemplate] = {VOLUNTEER_STANDARD.key: VOLUNTEER_STANDARD}


def for_kind(kind: str) -> list[FormTemplate]:
    return [template for template in TEMPLATES.values() if template.kind == kind]


def form_data(template: FormTemplate, language: str, charity_name: str) -> dict:
    """What `forms.create_form_sync` saves: the texts in `language`, the other two as translations, the questions
    with their labels in every language."""
    texts = {
        lang: {k: v.format(charity=charity_name) for k, v in values.items()} for lang, values in template.texts.items()
    }
    fields = []
    for item in template.fields:
        translations = {}
        for lang in texts:
            labels = list(item.option_labels.get(lang, ()))
            if lang == language:
                # The options are the English values: the form's own language keeps its labels for them too.
                if labels and labels != list(item.options):
                    translations[lang] = {"options": labels}
                continue
            entry = {"label": item.label[lang], "help_text": item.help_text.get(lang, "")}
            if labels:
                entry["options"] = labels
            translations[lang] = entry
        fields.append(
            {
                "maps_to": item.maps_to,
                "label": item.label[language],
                "help_text": item.help_text.get(language, ""),
                "field_type": item.field_type,
                "options": list(item.options),
                "required": item.required,
                "is_sensitive": item.sensitive,
                "translations": translations,
            }
        )
    return {
        **texts[language],
        "language": language,
        "translations": {lang: values for lang, values in texts.items() if lang != language},
        "fields": fields,
    }
