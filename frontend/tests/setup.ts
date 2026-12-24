/**
 * Vitest global setup — provides Nuxt auto-imports as globals.
 */
import { vi } from "vitest";
import { ref, computed, readonly, reactive, watch, onMounted } from "vue";

// Provide a proper localStorage mock (happy-dom doesn't include one)
const store: Record<string, string> = {};
const localStorageMock = {
  getItem: (key: string) => store[key] ?? null,
  setItem: (key: string, value: string) => { store[key] = value; },
  removeItem: (key: string) => { delete store[key]; },
  clear: () => { for (const k in store) delete store[k]; },
  get length() { return Object.keys(store).length; },
  key: (i: number) => Object.keys(store)[i] ?? null,
};
Object.defineProperty(globalThis, "localStorage", { value: localStorageMock, writable: true });

// happy-dom 20 holds a MutationObserver's callback on the observed node only through a WeakRef, so an observer stops
// firing after the next garbage collection (a full run triggers one at random). A browser keeps an observer alive
// while its node lives; `useCamLayer` relies on that for `html.cam`.
// Keep the callbacks strongly, as a browser would. No-op if happy-dom changes this.
const keptMutationCallbacks = new Set<unknown>();
const observeMutations = MutationObserver.prototype.observe;
MutationObserver.prototype.observe = function (target: Node, options?: MutationObserverInit) {
  observeMutations.call(this, target, options);
  const key = Object.getOwnPropertySymbols(target).find((symbol) => symbol.description === "mutationListeners");
  for (const listener of key ? (target as any)[key] ?? [] : []) {
    const callback = listener?.callback instanceof WeakRef ? listener.callback.deref() : undefined;
    if (callback) keptMutationCallbacks.add(callback);
  }
};

// Nuxt auto-imported Vue APIs
Object.assign(globalThis, { ref, computed, readonly, reactive, watch, onMounted });

// Stub useState — uses a plain ref (no cross-request state needed in tests)
(globalThis as any).useState = <T>(key: string, init?: () => T) => ref(init ? init() : null);

// Stub useRuntimeConfig
(globalThis as any).useRuntimeConfig = () => ({
  public: { apiBase: "http://localhost:8000/api/v1" },
});

// Stub navigateTo
(globalThis as any).navigateTo = vi.fn((path: string) => path);

// Stub useSignOut (pages that offer "another account" take it in setup; tests that check it stub their own)
(globalThis as any).useSignOut = () => vi.fn();

// Stub useAccountLocale (the header, the phone menu and My account save the language on the account)
(globalThis as any).useAccountLocale = () => ({ choose: vi.fn(), resolve: (code?: string) => code || "en" });

// Stub useI18n
(globalThis as any).useI18n = () => ({
  t: (key: string) => key,
  te: () => true,
  locale: ref("en"),
  locales: ref([]),
});

// Stub useRoute
(globalThis as any).useRoute = () => ({ path: "/", params: {}, query: {} });

// Stub definePageMeta / defineNuxtRouteMiddleware
(globalThis as any).definePageMeta = () => {};
(globalThis as any).defineNuxtRouteMiddleware = (fn: Function) => fn;
(globalThis as any).defineNuxtPlugin = (fn: Function) => fn;

// useConfirm stub: delegates to window.confirm/prompt so tests can keep using
// vi.stubGlobal("confirm", ...) to answer in-app dialogs. `choose` resolves to
// the value returned by an optional globalThis.__choose(options) stub.
(globalThis as any).useConfirm = () => ({
  confirm: async (o: string | { message: string }) => {
    const fn = (globalThis as any).confirm;
    return typeof fn === "function" ? !!fn(typeof o === "string" ? o : o.message) : true;
  },
  prompt: async (o: { message: string; defaultValue?: string }) => {
    const fn = (globalThis as any).prompt;
    return typeof fn === "function" ? fn(o.message, o.defaultValue) ?? null : null;
  },
  choose: async (o: unknown) => {
    const fn = (globalThis as any).__choose;
    return typeof fn === "function" ? fn(o) : null;
  },
});

// These composables are pure Vue, so tests use the real ones.
import { useRowAutosave } from "~/composables/useAutosave";
import { useUnsavedGuard } from "~/composables/useUnsavedGuard";
import { useFormat } from "~/composables/useFormat";
import { useOverlay } from "~/composables/useOverlay";
import { useRouteTab } from "~/composables/useRouteTab";

import { usePageTrail } from "~/composables/usePageTrail";

Object.assign(globalThis, { useRowAutosave, useUnsavedGuard, useFormat, useOverlay, useRouteTab, usePageTrail });

import { useCurrentUser } from "~/composables/useCurrentUser";

Object.assign(globalThis, { useCurrentUser });

// The organization's clock: pure over the (stubbed) charity and useI18n.
import { useOrgTime } from "~/composables/useOrgTime";

Object.assign(globalThis, { useOrgTime });
