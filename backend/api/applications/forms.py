"""Application form CRUD (sync; called through sync_to_async)."""

from django.db import transaction
from django.db.models import Count, Q
from fastapi import HTTPException

from api.applications.notify import active_members
from apps.applications import catalog, form_templates, translations
from apps.applications.models import ApplicationForm, ApplicationFormField, ApplicationSubmission, new_public_token

CHOICE_TYPES = {"select", "multi_select"}
MAX_OPTION_LENGTH = 120
TARGET_KEYS = ("volunteer_role_id", "team_id")


def _not_found():
    return HTTPException(status_code=404, detail="error.applications.form_not_found")


def _form_qs(charity):
    return (
        ApplicationForm.objects.filter(charity=charity)
        .select_related("volunteer_role", "team")
        .prefetch_related("fields")
        .annotate(
            new_count=Count("submissions", filter=Q(submissions__status=ApplicationSubmission.Status.NEW)),
            duplicate_count=Count("submissions", filter=Q(submissions__status=ApplicationSubmission.Status.DUPLICATE)),
            total_count=Count("submissions"),
        )
    )


def field_out(kind: str, f: ApplicationFormField) -> dict:
    standard = catalog.standard_field(kind, f.maps_to) if f.maps_to else None
    return {
        "id": f.id,
        "maps_to": f.maps_to,
        "label": f.label,
        "help_text": f.help_text,
        "field_type": f.field_type,
        "options": f.options or [],
        "required": f.required,
        "is_sensitive": f.is_sensitive,
        "sensitive": standard.sensitive if standard else f.is_sensitive,
        "locked": bool(standard and standard.locked),
        "translations": f.translations or {},
    }


def form_out(form: ApplicationForm) -> dict:
    return {
        "id": form.id,
        "kind": form.kind,
        "language": form.language,
        "translations": form.translations or {},
        "title": form.title,
        "intro": form.intro,
        "thank_you_text": form.thank_you_text,
        "consent_text": form.consent_text,
        "is_active": form.is_active,
        "public_token": form.public_token,
        "volunteer_role_id": form.volunteer_role_id,
        "volunteer_role_name": form.volunteer_role.name if form.volunteer_role_id and form.volunteer_role else "",
        "team_id": form.team_id,
        "team_name": form.team.name if form.team_id and form.team else "",
        "notify_user_ids": form.notify_user_ids or [],
        "fields": [field_out(form.kind, f) for f in form.fields.all()],
        "counts": {
            "new": getattr(form, "new_count", 0),
            "duplicate": getattr(form, "duplicate_count", 0),
            "total": getattr(form, "total_count", 0),
        },
        "created_at": form.created_at,
        "updated_at": form.updated_at,
    }


def list_forms_sync(charity, kinds: list[str]) -> list[dict]:
    return [form_out(f) for f in _form_qs(charity).filter(kind__in=kinds)]


def get_form(charity, form_id, access=None, action: str = "view") -> ApplicationForm:
    form = _form_qs(charity).filter(id=form_id).first()
    if form is None:
        raise _not_found()
    if access is not None:
        access.require(form.kind, action)
    return form


def form_detail_sync(charity, access, form_id) -> dict:
    return form_out(get_form(charity, form_id, access))


def templates_out(kind: str) -> list[dict]:
    return [
        {
            "key": template.key,
            "kind": template.kind,
            "title": {lang: texts["title"] for lang, texts in template.texts.items()},
            "question_count": len(template.fields),
        }
        for template in form_templates.for_kind(kind)
    ]


def catalog_out(charity, kind: str) -> dict:
    return {
        "kind": kind,
        "fields": [f.as_dict() for f in catalog.CATALOG[kind].values()],
        "default_fields": [{"key": key, "required": required} for key, required in catalog.DEFAULT_FIELDS[kind]],
        "default_consent_text": catalog.DEFAULT_CONSENT_TEXT[kind].format(charity=charity.name),
        "default_thank_you_text": catalog.DEFAULT_THANK_YOU[kind],
    }


# ── validation ──


def _check_targets(charity, kind: str, data: dict) -> None:
    """The role and team a volunteer form files its applicants under; other kinds have neither."""
    from apps.teams.models import Team
    from apps.volunteers.models import VolunteerRole

    if kind != ApplicationForm.Kind.VOLUNTEER and any(data.get(key) for key in TARGET_KEYS):
        raise HTTPException(status_code=400, detail="error.applications.volunteer_only_target")
    for key, model, code in (
        ("volunteer_role_id", VolunteerRole, "error.applications.role_not_found"),
        ("team_id", Team, "error.applications.team_not_found"),
    ):
        if data.get(key) and not model.objects.filter(charity=charity, id=data[key]).exists():
            raise HTTPException(status_code=404, detail=code)


def _check_notify(charity, user_ids) -> list[str]:
    wanted = {str(u) for u in user_ids or []}
    if not wanted:
        return []
    staff = {str(m.user_id) for m in active_members(charity).filter(user_id__in=wanted)}
    if staff != wanted:
        raise HTTPException(status_code=404, detail="error.membership.not_found")
    return sorted(staff)


def _fixed_choices(standard, wanted) -> list[str]:
    """A fixed-choice standard question offers the catalog's choices, or the subset the form picked (a form may
    leave out "other", say), always in the catalog's order."""
    picked = {str(o).strip() for o in wanted or []}
    subset = [choice for choice in standard.choices if choice in picked]
    return subset or list(standard.choices)


def _clean_translations(raw, base_lang: str, keys: tuple[str, ...]) -> dict:
    """The other languages' texts: the form's own language and empty texts are dropped."""
    out = {}
    for lang, values in (raw or {}).items():
        if lang == base_lang or lang not in translations.LANGUAGES or not isinstance(values, dict):
            continue
        entry = {key: str(values.get(key) or "").strip() for key in keys if str(values.get(key) or "").strip()}
        if entry:
            out[lang] = entry
    return out


def _field_translations(field: dict, base_lang: str, standard) -> dict:
    out = _clean_translations(field.get("translations"), base_lang, translations.FIELD_TEXTS)
    options = field["options"]
    if standard is not None and standard.choices:
        if not all(choice in catalog.CHOICE_LABELS for choice in options):
            return out  # codes the frontend translates itself (beneficiary lists): no labels written
        # Codes such as `female`: every language (the form's own too) gets the catalog's labels.
        for lang in translations.LANGUAGES:
            labels = [catalog.CHOICE_LABELS.get(choice, {}).get(lang, choice) for choice in options]
            out.setdefault(lang, {})["options"] = labels
        return out
    for lang, values in (field.get("translations") or {}).items():
        labels = [str(label).strip() for label in (values or {}).get("options") or []]
        # The form's own language has labels too when its options are not written in it (ready-made forms).
        if lang not in translations.LANGUAGES or not any(labels) or (lang == base_lang and labels == options):
            continue
        if len(labels) != len(options) or not all(labels) or any(len(label) > MAX_OPTION_LENGTH for label in labels):
            raise HTTPException(status_code=400, detail="error.applications.option_translations_mismatch")
        out.setdefault(lang, {})["options"] = labels
    return out


def _clean_field(kind: str, raw: dict, base_lang: str = "en") -> dict:
    field = {**raw, "label": raw["label"].strip(), "help_text": (raw.get("help_text") or "").strip()}
    standard = None
    if field["maps_to"]:
        standard = catalog.standard_field(kind, field["maps_to"])
        if standard is None:
            raise HTTPException(status_code=400, detail="error.applications.unknown_standard_field")
        # The record field decides the type; fixed choices come from the catalog.
        field["field_type"] = standard.field_type
        field["is_sensitive"] = False
        if standard.choices:
            field["options"] = _fixed_choices(standard, field.get("options"))
        if standard.locked:
            field["required"] = True
    if field["field_type"] in CHOICE_TYPES:
        options = list(dict.fromkeys(o.strip() for o in field.get("options") or [] if o and o.strip()))
        if not options:
            raise HTTPException(status_code=400, detail="error.applications.options_required")
        if any(len(o) > MAX_OPTION_LENGTH for o in options):
            raise HTTPException(status_code=400, detail="error.applications.option_too_long")
        field["options"] = options
    else:
        field["options"] = []
    field["translations"] = _field_translations(field, base_lang, standard)
    return field


def _clean_fields(kind: str, fields: list[dict], base_lang: str = "en") -> list[dict]:
    cleaned = [_clean_field(kind, f, base_lang) for f in fields]
    mapped = [f["maps_to"] for f in cleaned if f["maps_to"]]
    if len(mapped) != len(set(mapped)):
        raise HTTPException(status_code=400, detail="error.applications.duplicate_standard_field")
    if any(key not in mapped for key in catalog.locked_keys(kind)):
        raise HTTPException(status_code=400, detail="error.applications.required_field_missing")
    return cleaned


def _default_fields(kind: str) -> list[dict]:
    """New forms start with the kind's usual questions; the builder relabels them in the UI language."""
    defaults_for_options = {"aid_needs": catalog.DEFAULT_AID_NEEDS, "interests": catalog.DEFAULT_INTERESTS}
    return [
        {
            "maps_to": key,
            "label": catalog.DEFAULT_LABELS.get(key, key),
            "help_text": "",
            "field_type": "text",
            "options": list(defaults_for_options.get(key, ())),
            "required": required,
        }
        for key, required in catalog.DEFAULT_FIELDS[kind]
    ]


# ── writes ──


def _save_fields(form: ApplicationForm, fields: list[dict]) -> None:
    """Upsert by id so a field keeps its id across edits (someone may be filling the form right now);
    fields left out are removed. Submissions keep their own answer snapshots."""
    existing = {f.id: f for f in form.fields.all()}
    keep = set()
    for order, data in enumerate(fields):
        row = existing.get(data.get("id")) if data.get("id") else None
        row = row or ApplicationFormField(form=form)
        for key in (
            "maps_to",
            "label",
            "help_text",
            "field_type",
            "options",
            "required",
            "is_sensitive",
            "translations",
        ):
            setattr(row, key, data.get(key, getattr(row, key)))
        row.sort_order = order
        row.save()
        keep.add(row.id)
    for field_id, row in existing.items():
        if field_id not in keep:
            row.delete()


def _form_language(charity, wanted) -> str:
    if wanted in translations.LANGUAGES:
        return wanted
    default = (getattr(charity, "default_locale", "") or "en")[:2]
    return default if default in translations.LANGUAGES else "en"


def _with_template(charity, kind: str, data: dict) -> dict:
    """A form made from a ready-made template: its texts and questions, then whatever the caller sent."""
    template = form_templates.TEMPLATES.get(data.get("template") or "")
    if template is None:
        if not (data.get("title") or "").strip():
            raise HTTPException(status_code=400, detail="error.applications.title_required")
        return data
    if template.kind != kind:
        raise HTTPException(status_code=400, detail="error.applications.template_kind_mismatch")
    made = form_templates.form_data(template, data["language"], charity.name)
    sent = {key: value for key, value in data.items() if value not in (None, "", [], {})}
    if "consent_text" in sent and "translations" not in sent:
        # An own privacy notice: the template's translations of its notice no longer translate it.
        made["translations"] = {
            lang: {k: v for k, v in texts.items() if k != "consent_text"}
            for lang, texts in made["translations"].items()
        }
    return {**made, **sent, "fields": data.get("fields") or made["fields"]}


def create_form_sync(charity, user, access, data: dict) -> dict:
    kind = data["kind"]
    access.require(kind, "edit")
    _check_targets(charity, kind, data)
    data = _with_template(charity, kind, {**data, "language": _form_language(charity, data.get("language"))})
    language = data["language"]
    fields = _clean_fields(kind, data.get("fields") or _default_fields(kind), language)
    with transaction.atomic():
        form = ApplicationForm.objects.create(
            charity=charity,
            kind=kind,
            language=language,
            translations=_clean_translations(data.get("translations"), language, translations.FORM_TEXTS),
            title=data["title"].strip(),
            intro=data.get("intro", ""),
            thank_you_text=data.get("thank_you_text") or catalog.DEFAULT_THANK_YOU[kind],
            consent_text=data.get("consent_text") or catalog.DEFAULT_CONSENT_TEXT[kind].format(charity=charity.name),
            is_active=data.get("is_active", True),
            notify_user_ids=_check_notify(charity, data.get("notify_user_ids")),
            created_by=user,
            **{key: data.get(key) for key in TARGET_KEYS},
        )
        _save_fields(form, fields)
    return form_out(get_form(charity, form.id))


def _stale_consents_dropped(form: ApplicationForm, cleaned: dict, new_consent) -> dict:
    """When the form's own privacy notice changes, a translation of it left as it was is dropped (the page falls back to
    English, then the new text): nobody consents to an outdated notice in another language."""
    if new_consent is None or new_consent.strip() == form.consent_text.strip():
        return cleaned
    out = {}
    for lang, entry in cleaned.items():
        old = (form.translations or {}).get(lang, {}).get("consent_text", "")
        out[lang] = {k: v for k, v in entry.items() if not (k == "consent_text" and v == old)}
    return {lang: entry for lang, entry in out.items() if entry}


def update_form_sync(charity, access, form_id, data: dict) -> dict:
    form = get_form(charity, form_id, access, "edit")
    targets = {key: data[key] for key in TARGET_KEYS if key in data}
    _check_targets(charity, form.kind, targets)
    if data.get("language") and data["language"] != form.language:
        # The questions' canonical options are in the form's language and answers hold them: a form keeps its
        # language (make a new form, or edit the translations).
        raise HTTPException(status_code=400, detail="error.applications.language_fixed")
    language = form.language
    fields = _clean_fields(form.kind, data["fields"], language) if data.get("fields") is not None else None
    with transaction.atomic():
        raw = data["translations"] if data.get("translations") is not None else form.translations
        form.translations = _stale_consents_dropped(
            form, _clean_translations(raw, language, translations.FORM_TEXTS), data.get("consent_text")
        )
        for key in ("title", "intro", "thank_you_text", "consent_text", "is_active"):
            if data.get(key) is not None:
                setattr(form, key, data[key].strip() if isinstance(data[key], str) else data[key])
        for key, value in targets.items():
            setattr(form, key, value)
        if data.get("notify_user_ids") is not None:
            form.notify_user_ids = _check_notify(charity, data["notify_user_ids"])
        form.save()
        if fields is not None:
            _save_fields(form, fields)
    return form_out(get_form(charity, form.id))


def regenerate_token_sync(charity, access, form_id) -> dict:
    """The old link and its QR codes stop working at once."""
    form = get_form(charity, form_id, access, "edit")
    form.public_token = new_public_token()
    form.save(update_fields=["public_token", "updated_at"])
    return form_out(get_form(charity, form.id))


def delete_form_sync(charity, access, form_id) -> None:
    get_form(charity, form_id, access, "edit").delete()
