/** The app's languages. What a language has not translated yet reads in English. */
export type UiLocale = "en" | "tr" | "ar";

/** A language the account or the organization can hold (the server's list); "" on the account follows the organization. */
export type AccountLocale = "" | "en" | "tr";

const isAccountLocale = (code: string | null | undefined): code is "en" | "tr" => code === "en" || code === "tr";

/** The app's language for a signed-in person: the account's choice, then the organization's, then English. */
export function pickUiLocale(account: string | null | undefined, organization: string | null | undefined): "en" | "tr" {
  if (isAccountLocale(account)) return account;
  return isAccountLocale(organization) ? organization : "en";
}
