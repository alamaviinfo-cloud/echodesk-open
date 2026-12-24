import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, it, vi } from "vitest";
import { ref } from "vue";
import { useAccountLocale } from "~/composables/useAccountLocale";
import { pickUiLocale } from "~/utils/uiLocales";

const root = resolve(__dirname, "../..");

// The module skips a config it cannot find without a word; then a text missing in Arabic shows its key on screen.
it("keeps the vue-i18n config where the i18n module looks for it", () => {
  const name = readFileSync(resolve(root, "nuxt.config.ts"), "utf8").match(/vueI18n: "([^"]+)"/)?.[1];
  expect(name).toBeTruthy();
  const file = resolve(root, "i18n", name!);
  expect(existsSync(file)).toBe(true);
  expect(readFileSync(file, "utf8")).toContain('fallbackLocale: "en"');
});

it("keeps Arabic on the account like the other languages", async () => {
  expect(pickUiLocale("ar", "tr")).toBe("ar");
  expect(pickUiLocale("", "tr")).toBe("tr");
  expect(pickUiLocale("xx", null)).toBe("en");

  const g = globalThis as Record<string, any>;
  const [setLocale, patch] = [vi.fn(), vi.fn(async () => ({ id: "u-1", locale: "ar" }))];
  g.useI18n = () => ({ setLocale });
  g.useApi = () => ({ patch, resolveError: String });
  g.useToast = () => ({ error: vi.fn() });
  g.useCharity = () => ({ current: ref({ default_locale: "en" }) });
  g.useState = () => ref({ id: "u-1", locale: "en" });
  await useAccountLocale().choose("ar");
  expect(setLocale).toHaveBeenCalledWith("ar");
  expect(patch).toHaveBeenCalledWith("/auth/me", { locale: "ar" });
});
