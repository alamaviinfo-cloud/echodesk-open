import { vi } from "vitest";
import { defineComponent, h } from "vue";
import UiButton from "~/components/ui/Button.vue";
import UiCard from "~/components/ui/Card.vue";
import UiErrorState from "~/components/ui/ErrorState.vue";
import UiFormField from "~/components/ui/FormField.vue";
import UiInput from "~/components/ui/Input.vue";
import UiLabel from "~/components/ui/Label.vue";
import UiSkeleton from "~/components/ui/Skeleton.vue";
import UiSpinner from "~/components/ui/Spinner.vue";
import UiTextarea from "~/components/ui/Textarea.vue";
import PageHeader from "~/components/PageHeader.vue";
import EmptyState from "~/components/EmptyState.vue";

// Shared setup for the public pages (application, survey, feedback). Real UI components are used so that labels,
// aria-invalid and input attributes are exercised as users get them.

export const uiComponents = {
  UiButton,
  UiCard,
  UiErrorState,
  UiFormField,
  UiInput,
  UiLabel,
  UiSkeleton,
  UiSpinner,
  UiTextarea,
  PageHeader,
  EmptyState,
  NuxtLink: defineComponent({ props: ["to"], render() { return h("a", { href: String(this.to) }, this.$slots.default?.()); } }),
};

export interface FakeResponse { status?: number; body?: unknown; reject?: boolean }

/** Stubs global fetch; `respond(url, init)` returns the status/body for each call. */
export function mockFetch(respond: (url: string, init?: RequestInit) => FakeResponse) {
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    const { status = 200, body = {}, reject } = respond(url, init);
    if (reject) throw new TypeError("network");
    return { ok: status >= 200 && status < 300, status, json: async () => body };
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

/** Route, head and API-error globals the public pages read. */
export function stubPublicGlobals(route: { params?: Record<string, string>; query?: Record<string, string> } = {}) {
  const g = globalThis as Record<string, unknown>;
  g.useRoute = () => ({ path: "/", params: route.params ?? {}, query: route.query ?? {} });
  g.useHead = vi.fn();
  g.useApi = () => ({ resolveError: (err: { detail?: unknown }) => `resolved:${String(err?.detail)}` });
}

export function postBody(fetchMock: ReturnType<typeof mockFetch>, index = 1): Record<string, unknown> {
  const init = fetchMock.mock.calls[index]?.[1] as RequestInit | undefined;
  return JSON.parse(String(init?.body ?? "{}"));
}
