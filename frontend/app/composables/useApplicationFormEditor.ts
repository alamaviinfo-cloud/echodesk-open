import { computed, reactive, ref, watch } from "vue";
import type { ApplicationCatalog, ApplicationForm, ApplicationKind } from "~/types/applications";
import {
  CHOICE_TYPES,
  SUGGESTED_OPTION_KEYS,
  draftsFromForm,
  draftsValid,
  fieldsPayload,
  hasFixedChoices,
  parseOptions,
  standardDraft,
  type DraftField,
} from "~/utils/applicationForms";
import {
  emptyFieldTexts,
  fieldTextsOf,
  formTextsOf,
  formTranslationsPayload,
  isLang,
  optionsIncomplete,
  otherLanguages,
  type FieldTextsByLang,
  type FormTextsByLang,
  type Lang,
} from "~/utils/applicationTranslations";

export interface FormMeta {
  /** The language of the texts below and of each question's wording; chosen when the form is made, then fixed. */
  language: Lang;
  /** The form's texts in the other languages (all three kept; the payload sends the others, filled ones only). */
  translations: FormTextsByLang;
  title: string;
  intro: string;
  thank_you_text: string;
  consent_text: string;
  is_active: boolean;
  volunteer_role_id: string | null;
  team_id: string | null;
  notify_user_ids: string[];
}

const META_KEYS: (keyof FormMeta)[] = [
  "title", "intro", "thank_you_text", "consent_text", "is_active", "volunteer_role_id", "team_id",
  "notify_user_ids",
];

/**
 * The form builder's state: loads the field catalog (+ the form when editing), starts a new form
 * with the kind's usual questions labelled in the UI language, tracks unsaved changes, saves.
 */
export function useApplicationFormEditor(charityId: () => string, formId: string, newKind: ApplicationKind) {
  const { t, locale } = useI18n();
  const api = useApi();
  const isNew = formId === "new";
  // A new form is written in the language of the screen (its default labels come from it).
  const uiLang = locale?.value;

  const kind = ref<ApplicationKind>(newKind);
  const catalog = ref<ApplicationCatalog | null>(null);
  const saved = ref<ApplicationForm | null>(null);
  const state = ref<"loading" | "ready" | "error">("loading");
  const error = ref("");
  const saving = ref(false);
  const attempted = ref(false);
  const meta = reactive<FormMeta>({
    language: isLang(uiLang) ? uiLang : "en",
    translations: formTextsOf(),
    title: "", intro: "", thank_you_text: "", consent_text: "", is_active: true,
    volunteer_role_id: null, team_id: null, notify_user_ids: [],
  });
  const fields = ref<DraftField[]>([]);
  /** Each question's other languages, by its `uid` (kept beside the drafts so the question editors never drop them). */
  const fieldTexts = reactive<Record<string, FieldTextsByLang>>({});
  const snapshot = ref("");

  // A question added in the editor gets its (empty) other languages before anything renders them.
  watch(() => fields.value.map((f) => f.uid), (uids) => {
    for (const uid of uids) fieldTexts[uid] ??= emptyFieldTexts();
  }, { immediate: true });

  function body() {
    const others = { texts: fieldTexts, base: meta.language, catalog: catalog.value?.fields ?? [] };
    return {
      ...meta,
      title: meta.title.trim(),
      translations: formTranslationsPayload(meta.translations, meta.language),
      fields: fieldsPayload(fields.value, others),
    };
  }

  const current = () => JSON.stringify(body());
  const dirty = computed(() => state.value === "ready" && current() !== snapshot.value);
  const titleError = computed(() => (attempted.value && !meta.title.trim() ? t("applications.builder.errors.titleRequired") : ""));
  /** The first question whose option labels are written in another language only in part (the server refuses it). */
  const translationProblem = computed(() => {
    for (const lang of otherLanguages(meta.language)) {
      const field = fields.value.find((f) =>
        CHOICE_TYPES.has(f.field_type) && !hasFixedChoices(f, catalog.value?.fields ?? []) && optionsIncomplete(f.options, fieldTexts[f.uid]?.[lang]));
      if (field) return { uid: field.uid, lang };
    }
    return null;
  });

  function startNew(c: ApplicationCatalog) {
    meta.title = t(`applications.builder.defaultTitle.${c.kind}`);
    meta.consent_text = c.default_consent_text;
    meta.thank_you_text = c.default_thank_you_text;
    fields.value = c.default_fields.flatMap(({ key, required }) => {
      const field = c.fields.find((f) => f.key === key);
      if (!field) return [];
      const options = SUGGESTED_OPTION_KEYS.has(key) ? parseOptions(t(`applications.defaultOptions.${key}`)) : [];
      return [{ ...standardDraft(field, t(`applications.std.${key}`), options), required: field.locked || required }];
    });
  }

  function fill(form: ApplicationForm) {
    saved.value = form;
    kind.value = form.kind;
    for (const key of META_KEYS) (meta as Record<string, unknown>)[key] = Array.isArray(form[key]) ? [...(form[key] as string[])] : form[key] ?? null;
    meta.language = isLang(form.language) ? form.language : "en";
    meta.translations = formTextsOf(form.translations);
    for (const uid of Object.keys(fieldTexts)) delete fieldTexts[uid];
    for (const field of form.fields) fieldTexts[field.id] = fieldTextsOf(field);
    fields.value = draftsFromForm(form);
  }

  async function load() {
    state.value = "loading";
    try {
      const form = isNew ? null : await api.get<ApplicationForm>(`/charities/${charityId()}/application-forms/${formId}`);
      if (form) kind.value = form.kind;
      catalog.value = await api.get<ApplicationCatalog>(`/charities/${charityId()}/application-forms/catalog?kind=${kind.value}`);
      if (form) fill(form);
      else startNew(catalog.value);
      state.value = "ready";
      snapshot.value = current();
    } catch (err) {
      error.value = api.resolveError(err);
      state.value = "error";
    }
  }

  /** Returns the saved form, or null when something needs fixing (the caller shows the toast). */
  async function save(): Promise<ApplicationForm | null> {
    attempted.value = true;
    if (!meta.title.trim() || !draftsValid(fields.value) || translationProblem.value) return null;
    saving.value = true;
    try {
      const payload = body();
      // A form keeps the language it was made in (the server refuses a change: answers hold its options).
      const { language: _fixed, ...changes } = payload;
      const form = saved.value
        ? await api.patch<ApplicationForm>(`/charities/${charityId()}/application-forms/${saved.value.id}`, changes)
        : await api.post<ApplicationForm>(`/charities/${charityId()}/application-forms`, { ...payload, kind: kind.value });
      fill(form);
      snapshot.value = current();
      attempted.value = false;
      return form;
    } finally {
      saving.value = false;
    }
  }

  return {
    kind, catalog, saved, state, error, saving, attempted, meta, fields, fieldTexts, dirty, titleError, translationProblem,
    isNew, load, save, fill,
  };
}
