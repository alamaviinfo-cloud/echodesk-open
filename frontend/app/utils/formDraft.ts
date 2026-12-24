/**
 * A form page's draft on the device never holds sensitive fields: `draftOf` leaves them out and
 * `applyDraft` puts back only the form's own, non-sensitive keys of the same type.
 */
export function draftOf<T extends object>(form: T, sensitive: readonly string[]): Partial<T> {
  return Object.fromEntries(Object.entries(form).filter(([key]) => !sensitive.includes(key))) as Partial<T>;
}

export function applyDraft<T extends object>(form: T, value: unknown, sensitive: readonly string[]): boolean {
  if (!value || typeof value !== "object") return false;
  let applied = false;
  for (const [key, v] of Object.entries(value)) {
    if (sensitive.includes(key) || !(key in form)) continue;
    const current = (form as Record<string, unknown>)[key];
    if (typeof v !== typeof current || Array.isArray(v) !== Array.isArray(current)) continue;
    (form as Record<string, unknown>)[key] = v;
    applied = true;
  }
  return applied;
}
