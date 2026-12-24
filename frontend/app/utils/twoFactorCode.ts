/** Keeps only digits for an authenticator code; recovery codes ("abcde-fghjk") pass through. */
export function normalizeTwoFactorCode(value: string): string {
  const trimmed = value.trim();
  return /^[\d\s]+$/.test(trimmed) ? trimmed.replace(/\s/g, "") : trimmed.toLowerCase();
}
