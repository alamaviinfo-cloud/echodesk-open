/**
 * The public help center on the marketing site (`NUXT_PUBLIC_HELP_URL`, e.g. https://www.example.com/yardim).
 * Empty = no help links are shown.
 */
export function useHelpUrl() {
  const base = String(useRuntimeConfig().public.helpUrl || "").replace(/\/$/, "");
  return {
    enabled: !!base,
    /** `path` is a help article under the base, e.g. "assessments/collect". */
    url: (path = "") => (base && path ? `${base}/${path.replace(/^\//, "")}` : base),
  };
}
