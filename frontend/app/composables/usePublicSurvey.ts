import { ref } from "vue";
import type { LocalizedText, PublicSurveyOut, SurveyLang } from "~/types/surveys";
import type { Answers } from "~/utils/surveys/conditions";
import { newUuid } from "~/utils/surveys/sync";
import { isSurveyLang } from "~/utils/surveys/text";

type LoadState = "loading" | "ready" | "notFound" | "error";

/** Server answers about one question → the renderer's wording (`surveys.renderer.errors.*`). */
const QUESTION_ERRORS: Record<string, string> = {
  "error.surveys.answer_required": "required",
  "error.surveys.invalid_answer": "invalid",
};
/** Refusals of the whole form → `surveys.public.errors.*`. */
const FORM_ERRORS: Record<string, string> = {
  "error.surveys.already_answered": "alreadyAnswered",
  "error.surveys.invalid_ticket": "expired",
  "error.surveys.form_expired": "expired",
  "error.surveys.too_fast": "tooFast",
  "error.surveys.closed": "closed",
  "error.surveys.not_found": "closed",
  "error.surveys.version_mismatch": "expired",
};

const KEY_PREFIX = "echodesk-survey-key:";

/** The random key that marks "this device answered" (one response per person on a public link). */
function respondentKey(token: string): string {
  const name = `${KEY_PREFIX}${token}`;
  try {
    const kept = localStorage.getItem(name);
    if (kept && kept.length >= 16) return kept;
    const made = `${newUuid()}${newUuid()}`.replace(/-/g, "").slice(0, 40);
    localStorage.setItem(name, made);
    return made;
  } catch {
    // Storage blocked (private browsing): a key for this visit only.
    return newUuid().replace(/-/g, "");
  }
}

/**
 * The public survey link (`/survey/[token]`): no login, so it calls the API with `fetch` like the other public
 * pages (no tokens to attach). The honeypot, the signed ticket and the device key go with every answer.
 */
export function usePublicSurvey(token: string) {
  const config = useRuntimeConfig();
  const { locale } = useI18n();
  const base = `${config.public.apiBase}/public/surveys/${encodeURIComponent(token)}`;
  const survey = ref<PublicSurveyOut | null>(null);
  const state = ref<LoadState>("loading");
  const lang = ref<SurveyLang>("en");
  const answers = ref<Answers>({});
  const consent = ref(false);
  const consentError = ref(false);
  /** Honeypot: a hidden "website" input people never see; bots fill it. */
  const website = ref("");
  const submitting = ref(false);
  /** `surveys.public.errors.*` key of a refusal of the whole form. */
  const submitError = ref("");
  /** `surveys.renderer.errors.*` key per question the server refused. */
  const questionErrors = ref<Record<string, string>>({});
  const thankYou = ref<LocalizedText | null>(null);
  const clientUuid = newUuid();

  async function load() {
    state.value = "loading";
    try {
      const res = await fetch(base);
      if (res.status === 404) return void (state.value = "notFound");
      if (!res.ok) throw new Error(String(res.status));
      const data = (await res.json()) as PublicSurveyOut;
      const mine = locale.value.slice(0, 2);
      lang.value = isSurveyLang(mine) && data.languages.includes(mine) ? mine : data.default_language;
      survey.value = data;
      state.value = "ready";
    } catch {
      state.value = "error";
    }
  }

  function showRefusal(status: number, body: { detail?: unknown; question_key?: unknown }): string | null {
    const detail = typeof body.detail === "string" ? body.detail : "";
    const key = typeof body.question_key === "string" ? body.question_key : null;
    if (detail === "error.surveys.consent_required") consentError.value = true;
    else if (key && QUESTION_ERRORS[detail]) questionErrors.value = { [key]: QUESTION_ERRORS[detail]! };
    else submitError.value = FORM_ERRORS[detail] ?? (status === 429 ? "tooMany" : "generic");
    return key;
  }

  /** Sends the visible answers; returns a question to focus when the server refused one. */
  async function submit(visible: Answers): Promise<string | null> {
    if (!survey.value || submitting.value) return null;
    submitError.value = "";
    questionErrors.value = {};
    consentError.value = !consent.value;
    if (!consent.value) return null;
    submitting.value = true;
    try {
      const res = await fetch(`${base}/responses`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          version_id: survey.value.version.id, language: lang.value, answers: visible, consent: true,
          ticket: survey.value.ticket, respondent_key: respondentKey(token), website: website.value, client_uuid: clientUuid,
        }),
      });
      const body = (await res.json().catch(() => ({}))) as Record<string, unknown>;
      if (!res.ok) return showRefusal(res.status, body);
      thankYou.value = (body.thank_you as LocalizedText | undefined) ?? survey.value.thank_you;
      return null;
    } catch {
      submitError.value = "network";
      return null;
    } finally {
      submitting.value = false;
    }
  }

  return { survey, state, lang, answers, consent, consentError, website, submitting, submitError, questionErrors, thankYou, load, submit };
}
