import { fieldTranslationsPayload, type FieldTextsByLang, type Lang } from "~/utils/applicationTranslations";
import type {
  ApplicationCatalogField,
  ApplicationFieldType,
  ApplicationForm,
  ApplicationFormField,
  ApplicationKind,
} from "~/types/applications";

/**
 * Builder logic for public application forms (staff side): the editable draft of
 * the questions, validation before saving, the API payload, and the share link /
 * QR / iframe snippet. Pure functions so they are unit-tested without a page.
 */

export const CUSTOM_FIELD_TYPES: ApplicationFieldType[] = [
  "text", "long_text", "number", "date", "select", "multi_select", "yes_no", "file",
];
export const CHOICE_TYPES = new Set<ApplicationFieldType>(["select", "multi_select"]);
/** Standard multi-choice fields whose options the staff write (the builder suggests some). */
export const SUGGESTED_OPTION_KEYS = new Set(["aid_needs", "interests"]);
/** Roles the applicant picks: matched to the catalog by name, they wait for a coordinator's confirmation. */
export const ROLE_FIELD = "preferred_roles";

export interface DraftField {
  /** Stable v-for key: the saved id, or a temporary one for new questions. */
  uid: string;
  id: string | null;
  maps_to: string;
  label: string;
  help_text: string;
  field_type: ApplicationFieldType;
  options: string[];
  required: boolean;
  is_sensitive: boolean;
  /** Standard field the record can't exist without. */
  locked: boolean;
  /** Effective sensitivity (standard: the record's privacy rules; custom: is_sensitive). */
  sensitive: boolean;
}

let tempId = 0;
const newUid = () => `new-${++tempId}`;

/** The question's other languages live beside the draft (`fieldTextsOf`, keyed by `uid`), not on it. */
export function draftFromField(field: ApplicationFormField): DraftField {
  const { translations: _others, ...own } = field;
  return { uid: field.id, ...own, options: [...field.options] };
}

export function draftsFromForm(form: Pick<ApplicationForm, "fields">): DraftField[] {
  return form.fields.map(draftFromField);
}

export function standardDraft(field: ApplicationCatalogField, label: string, options: string[] = []): DraftField {
  return {
    uid: newUid(),
    id: null,
    maps_to: field.key,
    label,
    help_text: "",
    field_type: field.field_type,
    options: field.choices.length ? [...field.choices] : options,
    required: field.locked,
    is_sensitive: false,
    locked: field.locked,
    sensitive: field.sensitive,
  };
}

export function parseOptions(text: string): string[] {
  return [...new Set(text.split(/[\n,]/).map((o) => o.trim()).filter(Boolean))];
}

/** i18n keys of what's wrong with a question ("" = fine). */
export function fieldProblems(field: DraftField): { label: string; options: string } {
  return {
    label: field.label.trim() ? "" : "applications.builder.errors.labelRequired",
    options: CHOICE_TYPES.has(field.field_type) && field.options.length === 0 ? "applications.builder.errors.optionsRequired" : "",
  };
}

export function draftsValid(fields: DraftField[]): boolean {
  return fields.length > 0 && fields.every((f) => {
    const p = fieldProblems(f);
    return !p.label && !p.options;
  });
}

/** Whether a standard field offers the catalog's fixed choices (gender…): labelled by the server in every language. */
export function hasFixedChoices(field: Pick<DraftField, "maps_to">, catalog: ApplicationCatalogField[]): boolean {
  return !!field.maps_to && !!catalog.find((c) => c.key === field.maps_to)?.choices.length;
}

/** The other languages of each question (by `uid`), sent along when the builder edits them. */
export interface FieldTranslationsInput {
  texts: Record<string, FieldTextsByLang>;
  base: Lang;
  catalog: ApplicationCatalogField[];
}

export function fieldsPayload(fields: DraftField[], others?: FieldTranslationsInput) {
  return fields.map((f) => {
    const options = CHOICE_TYPES.has(f.field_type) ? f.options : [];
    const item = {
      id: f.id,
      maps_to: f.maps_to,
      label: f.label.trim(),
      help_text: f.help_text.trim(),
      field_type: f.field_type,
      options,
      required: f.locked || f.required,
      is_sensitive: f.maps_to ? false : f.is_sensitive,
    };
    if (!others) return item;
    const fixed = hasFixedChoices(f, others.catalog);
    return { ...item, translations: fieldTranslationsPayload(options, others.texts[f.uid], others.base, fixed) };
  });
}

// ── Sharing ──

export function publicFormUrl(origin: string, token: string): string {
  return `${origin}/apply/${encodeURIComponent(token)}`;
}

export function statusPageUrl(origin: string): string {
  return `${origin}/apply/status`;
}

const escapeAttr = (value: string) => value.replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;");

/**
 * An <iframe> for the charity's website. `?embed=1` drops the page chrome; the form
 * posts its height ({type: "ngo-form:height"}) so the small script resizes the frame.
 */
export function embedSnippet(origin: string, token: string, title: string): string {
  const frameId = `ngo-form-${token.slice(0, 8).replace(/[^A-Za-z0-9_-]/g, "")}`;
  const src = `${publicFormUrl(origin, token)}?embed=1`;
  return [
    `<iframe id="${frameId}" src="${escapeAttr(src)}" title="${escapeAttr(title)}" loading="lazy"`,
    `  style="width:100%;min-height:720px;border:0;" allow="camera"></iframe>`,
    "<script>",
    "window.addEventListener(\"message\", function (e) {",
    `  var frame = document.getElementById("${frameId}");`,
    `  if (!frame || e.source !== frame.contentWindow || e.origin !== "${origin}") return;`,
    "  if (e.data && e.data.type === \"ngo-form:height\") frame.style.height = e.data.height + \"px\";",
    "});",
    "</script>",
  ].join("\n");
}
