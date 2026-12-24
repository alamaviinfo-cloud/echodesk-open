import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, it } from "vitest";

const root = resolve(__dirname, "../..");

// The module skips a config it cannot find without a word; then a text missing in Arabic shows its key on screen.
it("keeps the vue-i18n config where the i18n module looks for it", () => {
  const name = readFileSync(resolve(root, "nuxt.config.ts"), "utf8").match(/vueI18n: "([^"]+)"/)?.[1];
  expect(name).toBeTruthy();
  const file = resolve(root, "i18n", name!);
  expect(existsSync(file)).toBe(true);
  expect(readFileSync(file, "utf8")).toContain('fallbackLocale: "en"');
});
