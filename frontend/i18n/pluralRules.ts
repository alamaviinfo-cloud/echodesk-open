/**
 * Arabic plural rule for vue-i18n. CLDR gives Arabic six forms, picked by the count: 0, 1, 2, 3-10 (mod 100),
 * 11-99 (mod 100), and everything else. A message that lists six forms ("zero | one | two | few | many | other")
 * uses them. Messages with fewer forms (the older Arabic strings and the English fallbacks carry two or three)
 * keep vue-i18n's own rule, so nothing written before this rule changes meaning.
 */
export const ARABIC_PLURAL_FORMS = 6;

export function arabicPlural(choice: number, choicesLength: number, orgRule?: (choice: number, choicesLength: number) => number): number {
  if (choicesLength !== ARABIC_PLURAL_FORMS) {
    if (orgRule) return orgRule(choice, choicesLength);
    // vue-i18n's default: 2 forms are one/other, 3 forms are zero/one/other.
    if (choicesLength === 2) return choice ? (choice > 1 ? 1 : 0) : 1;
    return choice ? (choice > 1 ? 2 : 1) : 0;
  }
  const n = Math.abs(Math.trunc(choice));
  if (n === 0) return 0;
  if (n === 1) return 1;
  if (n === 2) return 2;
  const mod = n % 100;
  if (mod >= 3 && mod <= 10) return 3;
  if (mod >= 11 && mod <= 99) return 4;
  return 5;
}
