/**
 * Auto-imported helpers referenced directly inside Vue `<template>` expressions.
 *
 * A template that uses another auto-imported helper needs it added here, or `vue-tsc` fails with TS2339.
 * Everything else is imported in `<script setup>` (either explicitly or via Nuxt's
 * `declare global` types). Narrowing `ComponentCustomProperties` in `.nuxt/types/imports.d.ts`
 * avoids instantiating ~2,000 `UnwrapRef<typeof import(...)>` properties on every `.vue` file
 * (~6.4M TypeScript symbols and ~2.46 GB RSS) while keeping runtime
 * template transforms working as before.
 */
export const TEMPLATE_AUTO_IMPORTS = new Set(["navigateTo"]);

const CUSTOM_PROPS_RE = /(interface\s+ComponentCustomProperties\s*\{)([\s\S]*?)(\n\s*\})/;
const PROP_LINE_RE = /^\s*readonly\s+([A-Za-z0-9_$]+)\s*:/;

/**
 * Filter Nuxt's generated `types/imports.d.ts` `ComponentCustomProperties` block down to
 * `allowed`, leaving `declare global` and all other declarations intact. Throws loudly if
 * `ComponentCustomProperties` changed shape so narrowing can never silently stop working.
 */
export function narrowTemplateImports(dts, allowed = TEMPLATE_AUTO_IMPORTS) {
  if (!dts.includes("ComponentCustomProperties")) return dts;
  if (!CUSTOM_PROPS_RE.test(dts)) {
    throw new Error("narrowTemplateImports: ComponentCustomProperties block did not match expected declaration pattern");
  }
  return dts.replace(CUSTOM_PROPS_RE, (_full, open, body, close) => {
    const lines = body.split("\n");
    const nonEmpty = lines.filter((line) => line.trim().length > 0);
    let matchedAny = false;
    const kept = lines.filter((line) => {
      const match = line.match(PROP_LINE_RE);
      if (!match) return false;
      matchedAny = true;
      return allowed.has(match[1]);
    });
    if (nonEmpty.length > 0 && !matchedAny) {
      throw new Error("narrowTemplateImports: ComponentCustomProperties entries did not match expected readonly property pattern");
    }
    return kept.length > 0 ? `${open}\n${kept.join("\n")}${close}` : `${open}}`;
  });
}

/**
 * Installs the template auto-import narrower on Nuxt's `types/imports.d.ts` template.
 * Fails loudly if the template is missing and guards against repeated wrapping across rebuilds.
 */
export function installTemplateImportsNarrower(app, allowed = TEMPLATE_AUTO_IMPORTS) {
  const tpl = app?.templates?.find((t) => t.filename === "types/imports.d.ts");
  if (!tpl?.getContents) {
    throw new Error('narrowTemplateImports: Nuxt template "types/imports.d.ts" with getContents not found');
  }
  if (tpl.__narrowed) return;
  tpl.__narrowed = true;
  const original = tpl.getContents;
  tpl.getContents = async (data) => narrowTemplateImports(await original(data), allowed);
}
