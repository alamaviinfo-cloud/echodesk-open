import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import SurveyPage from "~/pages/survey/[token].vue";
import UiIconButton from "~/components/ui/IconButton.vue";
import type { PublicSurveyOut } from "~/types/surveys";
import { normalizeQuestion } from "~/utils/surveys/builder";
import { ref } from "vue";
import { mockFetch, stubPublicGlobals, uiComponents } from "../utils/publicFixtures";

function makeSurvey(overrides: Partial<PublicSurveyOut> = {}): PublicSurveyOut {
  return {
    title: { tr: "Memnuniyet anketi", ar: "استبيان الرضا" }, description: { tr: "Görüşleriniz önemli." }, thank_you: { tr: "Teşekkürler!", ar: "شكراً" },
    consent_text: { tr: "Onay metni", ar: "نص الموافقة" }, languages: ["tr", "ar"], default_language: "tr", anonymous: true,
    one_response_per_person: true, charity_name: "Example Foundation", charity_logo_url: "", charity_privacy_url: "https://foundation.test/privacy",
    version: { id: "v-1", number: 1, definition: { sections: [{ key: "s_1", title: {}, description: {}, show_if: null, questions: [
      normalizeQuestion({ key: "q_score", type: "rating", required: true, text: { tr: "Puanınız", ar: "تقييمك" } }),
      normalizeQuestion({ key: "q_why", type: "long_text", text: { tr: "Neden?" }, show_if: { question: "q_score", op: "lte", value: 2 } }),
    ] }] } },
    ticket: "tic-1",
    ...overrides,
  };
}

function mountPage() {
  stubPublicGlobals({ params: { token: "tok-9" } });
  return mount(SurveyPage, { global: { components: { ...uiComponents, UiIconButton } }, attachTo: document.body });
}

const lastBody = (fetchMock: ReturnType<typeof mockFetch>) => JSON.parse(String(fetchMock.mock.calls.at(-1)![1]!.body));

/** Turkish UI; the renderer asks for its words in the survey language (an empty `{}` adds nothing). */
function stubI18n() {
  (globalThis as Record<string, unknown>).useI18n = () => ({
    t: (key: string, params?: Record<string, unknown>) => (params && Object.keys(params).length ? `${key}:${JSON.stringify(params)}` : key),
    te: () => true,
    locale: ref("tr"),
  });
}

beforeEach(() => {
  stubI18n();
  localStorage.clear();
});
afterEach(() => {
  vi.unstubAllGlobals();
  document.body.innerHTML = "";
});

describe("public survey page", () => {
  it("shows the organization and the survey, and switches to Arabic right to left", async () => {
    mockFetch(() => ({ body: makeSurvey() }));
    const wrapper = mountPage();
    await flushPromises();
    expect(wrapper.find("[data-testid=public-brand]").text()).toContain("Example Foundation");
    expect(wrapper.find("h1").text()).toBe("Memnuniyet anketi");
    expect(wrapper.find("[data-testid=survey-anonymous]").exists()).toBe(true);
    expect(wrapper.find("[data-testid=survey-public]").attributes("dir")).toBe("ltr");

    await wrapper.find("[data-testid=survey-language-switch] [data-lang=ar]").trigger("click");
    expect(wrapper.find("[data-testid=survey-public]").attributes("dir")).toBe("rtl");
    expect(wrapper.find("[data-testid=survey-renderer]").attributes("lang")).toBe("ar");
    expect(wrapper.find("h1").text()).toBe("استبيان الرضا");
    expect(wrapper.find("[data-question=q_score] label").text()).toContain("تقييمك");
  });

  it("asks for the consent tick before sending anything", async () => {
    const fetchMock = mockFetch(() => ({ body: makeSurvey() }));
    const wrapper = mountPage();
    await flushPromises();
    await wrapper.find("[data-rating='4']").trigger("click");
    await wrapper.find("[data-testid=survey-form]").trigger("submit");
    await flushPromises();
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(wrapper.find("[data-testid=survey-consent]").text()).toContain("surveys.public.consentRequired");
  });

  it("sends visible answers with the ticket, honeypot and device key, then thanks", async () => {
    const fetchMock = mockFetch((url) => (url.endsWith("/responses") ? { status: 201, body: { thank_you: { tr: "Sağ olun!" } } } : { body: makeSurvey() }));
    const wrapper = mountPage();
    await flushPromises();
    await wrapper.find("[data-rating='5']").trigger("click");
    await wrapper.find("[data-testid=survey-consent-box]").setValue(true);
    await wrapper.find("[data-testid=survey-form]").trigger("submit");
    await flushPromises();
    const [url, init] = fetchMock.mock.calls.at(-1)!;
    expect(url).toBe("http://localhost:8000/api/v1/public/surveys/tok-9/responses");
    expect(init!.method).toBe("POST");
    const body = lastBody(fetchMock);
    expect(body).toMatchObject({ version_id: "v-1", language: "tr", answers: { q_score: 5 }, consent: true, ticket: "tic-1", website: "" });
    expect(body.respondent_key).toMatch(/^[0-9a-f]{16,64}$/);
    expect(localStorage.getItem("echodesk-survey-key:tok-9")).toBe(body.respondent_key);
    expect(wrapper.find("[data-testid=survey-thanks]").text()).toContain("Sağ olun!");
  });

  it("shows the server's refusal on the question it names, and 'already answered' on the form", async () => {
    let answer: { status: number; body: unknown } = { status: 400, body: { detail: "error.surveys.invalid_answer", question_key: "q_score" } };
    mockFetch((url) => (url.endsWith("/responses") ? answer : { body: makeSurvey() }));
    const wrapper = mountPage();
    await flushPromises();
    await wrapper.find("[data-rating='1']").trigger("click");
    await wrapper.find("[data-testid=survey-consent-box]").setValue(true);
    await wrapper.find("[data-testid=survey-form]").trigger("submit");
    await flushPromises();
    expect(wrapper.find("[data-question=q_score] [data-testid=survey-question-error]").text()).toBe("surveys.renderer.errors.invalid");

    answer = { status: 409, body: { detail: "error.surveys.already_answered" } };
    await wrapper.find("[data-testid=survey-form]").trigger("submit");
    await flushPromises();
    expect(wrapper.find("[data-testid=survey-submit-error]").text()).toContain("surveys.public.errors.alreadyAnswered");
  });

  it("says when the link is closed or unknown", async () => {
    mockFetch(() => ({ status: 404, body: { detail: "error.surveys.not_found" } }));
    const wrapper = mountPage();
    await flushPromises();
    expect(wrapper.text()).toContain("surveys.public.notFound");
  });
});
