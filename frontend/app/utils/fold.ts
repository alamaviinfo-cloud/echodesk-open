/**
 * Accent- and case-insensitive form of a text for matching, so "gonullu" finds "Gönüllüler" and
 * "/gorev" finds "/görev". Shared by ⌘K and the pickers.
 *
 * Mirrors the backend's `apps/common/text.py` `fold_ascii` step for step, so a word typed without its accents
 * finds what the server matched and the client highlights the same thing:
 * Turkish capitals first (I→ı, İ→i), lower case, NFKD (compatibility forms: "ﬁ" → "fi", full-width → ASCII),
 * every non-spacing mark dropped (accents, Arabic harakat), then ı→i. Letters without a decomposition stay ("ß").
 */
export function fold(text: string): string {
  return (text ?? "")
    .replace(/I/g, "ı")
    .replace(/İ/g, "i")
    .toLowerCase()
    .normalize("NFKD")
    .replace(/\p{Mn}/gu, "")
    .replace(/ı/g, "i");
}

const words = (text: string) => text.split(/[^\p{L}\p{N}]+/u).filter(Boolean);

