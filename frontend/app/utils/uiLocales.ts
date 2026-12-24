/** The app's languages. What a language has not translated yet reads in English. */
export type UiLocale = "en" | "tr" | "ar";

/** The language an account holds; "" follows the organization. */
export type AccountLocale = "" | UiLocale;

const isUiLocale = (code: string | null | undefined): code is UiLocale => code === "en" || code === "tr" || code === "ar";

/** The app's language for a signed-in person: the account's choice, then the organization's, then English. */
export function pickUiLocale(account: string | null | undefined, organization: string | null | undefined): UiLocale {
  if (isUiLocale(account)) return account;
  return isUiLocale(organization) ? organization : "en";
}
