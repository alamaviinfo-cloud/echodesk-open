import { computed, reactive, ref } from "vue";
import type { ApplyAnswer, PublicApplicationForm, PublicApplicationResult } from "~/types/applications";
import { buildSubmission, emptyAnswer, splitSteps, validateFields } from "~/utils/apply";

type LoadState = "loading" | "ready" | "notFound" | "error";

/** Server answers about one question → the page's own wording. */
const FIELD_ERRORS: Record<string, string> = {
  "error.applications.answer_required": "apply.errors.required",
  "error.applications.invalid_answer": "apply.errors.invalid",
  "error.applications.file_too_large": "apply.errors.fileTooLarge",
  "error.applications.file_type": "apply.errors.fileType",
  "error.applications.too_many_files": "apply.errors.tooManyFiles",
  // Decision 6 (int4): a volunteer form's date of birth under 18 (the question comes back as `field_id`).
  "error.volunteers.under_minimum_age": "apply.errors.underMinimumAge",
};

/** Refusals of the shared upload pipeline that name no question: a virus, a scanner outage, a broken image. */
const UPLOAD_ERRORS: Record<string, string> = {
  "error.uploads.infected": "apply.errors.fileInfected",
  "error.uploads.scan_unavailable": "apply.errors.scanUnavailable",
  "error.uploads.image_unreadable": "apply.errors.imageUnreadable",
};

/**
 * State of the public application page (`/apply/[token]`): load the form, step through
 * long forms, validate each step, send the answers + documents as multipart.
 * Public and unauthenticated, so it talks to the API with `fetch` like the other
 * public pages (no tokens to attach or refresh).
 *
 * Languages: the form is read in `lang` (tr / en / ar) when it has it, else in its own language; the server
 * says which it sent (`language`) and which it has (`languages`). Switching reads the form again and keeps the answers
 * (questions keep their ids; a choice answer is the option's value, never its label). The submit names the language
 * the applicant read.
 */
export function useApplyForm(token: string, initialLang = "") {
  const config = useRuntimeConfig();
  const base = `${config.public.apiBase}/public/forms/${encodeURIComponent(token)}`;

  const form = ref<PublicApplicationForm | null>(null);
  const state = ref<LoadState>("loading");
  const answers = reactive<Record<string, ApplyAnswer>>({});
  const errors = reactive<Record<string, string>>({});
  const step = ref(0);
  const consent = ref(false);
  const consentError = ref(false);
  /** Honeypot: a hidden "website" input people never see; bots fill it. */
  const website = ref("");
  const submitting = ref(false);
  const submitError = ref("");
  const result = ref<PublicApplicationResult | null>(null);
  const lang = ref(initialLang);
  const switching = ref(false);

  const steps = computed(() => (form.value ? splitSteps(form.value.fields) : []));
  const currentFields = computed(() => steps.value[step.value] ?? []);
  const isLastStep = computed(() => step.value >= steps.value.length - 1);

  async function fetchForm(wanted: string): Promise<Response> {
    return fetch(wanted ? `${base}?${new URLSearchParams({ lang: wanted })}` : base);
  }

  function show(data: PublicApplicationForm) {
    for (const field of data.fields) if (!(field.id in answers)) answers[field.id] = emptyAnswer(field);
    form.value = data;
  }

  async function load() {
    state.value = "loading";
    try {
      const res = await fetchForm(lang.value);
      if (res.status === 404) {
        state.value = "notFound";
        return;
      }
      if (!res.ok) throw new Error(String(res.status));
      show((await res.json()) as PublicApplicationForm);
      state.value = "ready";
    } catch {
      state.value = "error";
    }
  }

  /** Reads the form in another language; the answers stay. A failure leaves the form as it was. */
  async function switchLanguage(next: string) {
    if (!form.value || next === form.value.language || switching.value) return;
    switching.value = true;
    try {
      const res = await fetchForm(next);
      if (!res.ok) throw new Error(String(res.status));
      lang.value = next;
      show((await res.json()) as PublicApplicationForm);
    } catch {
      submitError.value = "apply.errors.network";
    } finally {
      switching.value = false;
    }
  }

  function setErrors(found: Record<string, string>) {
    for (const key of Object.keys(errors)) delete errors[key];
    Object.assign(errors, found);
  }

  function clearError(fieldId: string) {
    delete errors[fieldId];
  }

  /** Validates the visible step; returns the first problem field id (in form order) or null. */
  function checkStep(): string | null {
    if (!form.value) return null;
    const found = validateFields(currentFields.value, answers, form.value.limits, form.value.kind);
    setErrors(found);
    return currentFields.value.find((f) => found[f.id])?.id ?? null;
  }

  function next(): string | null {
    const invalid = checkStep();
    if (!invalid && !isLastStep.value) step.value += 1;
    return invalid;
  }

  function back() {
    if (step.value > 0) step.value -= 1;
  }

  function showServerError(status: number, body: { detail?: unknown; field_id?: string }) {
    const detail = typeof body.detail === "string" ? body.detail : "";
    if (body.field_id && form.value) {
      const index = steps.value.findIndex((s) => s.some((f) => f.id === body.field_id));
      if (index >= 0) step.value = index;
      errors[body.field_id] = FIELD_ERRORS[detail] ?? "apply.errors.invalid";
    }
    if (detail === "error.applications.form_expired" || detail === "error.applications.invalid_ticket") {
      submitError.value = "apply.errors.expired";
    } else if (UPLOAD_ERRORS[detail]) {
      submitError.value = UPLOAD_ERRORS[detail];
    } else if (status === 429) {
      submitError.value = "apply.errors.tooMany";
    } else if (status >= 500) {
      // Our side failed (the file could not be stored): nothing to fix in the answers, so no "check the marked questions".
      submitError.value = "apply.errors.tryAgain";
    } else {
      submitError.value = detail === "error.applications.too_fast" ? "apply.errors.tooFast" : "apply.errors.fixAndRetry";
    }
  }

  /** Returns the id of a field to focus when something needs fixing. */
  async function submit(): Promise<string | null> {
    if (!form.value || submitting.value) return null;
    submitError.value = "";
    const invalid = checkStep();
    consentError.value = !consent.value;
    if (invalid || !consent.value) return invalid ?? "consent";
    submitting.value = true;
    try {
      const res = await fetch(`${base}/submit`, {
        method: "POST",
        body: buildSubmission(form.value, answers, consent.value, website.value),
      });
      const body = (await res.json().catch(() => ({}))) as Record<string, unknown>;
      if (!res.ok) {
        showServerError(res.status, body);
        return (body.field_id as string) ?? null;
      }
      result.value = body as unknown as PublicApplicationResult;
      return null;
    } catch {
      submitError.value = "apply.errors.network";
      return null;
    } finally {
      submitting.value = false;
    }
  }

  return {
    form, state, answers, errors, step, steps, currentFields, isLastStep, consent, consentError, website,
    submitting, submitError, result, switching, load, switchLanguage, next, back, submit, clearError,
  };
}
