import type { ConfirmOptions } from "~/composables/useConfirm";

/** A record name longer than this is cut with "…" on the button (the message still carries the whole name). */
export const CONFIRM_SUBJECT_MAX = 40;

type Translate = (key: string, params?: Record<string, unknown>) => string;

export function shortSubject(subject: string, max = CONFIRM_SUBJECT_MAX): string {
  const clean = subject.replace(/\s+/g, " ").trim();
  return clean.length > max ? `${clean.slice(0, max - 1).trimEnd()}…` : clean;
}

/**
 * The confirm button's label. In the glass design a named confirmation reads "<verb> <subject>"; the
 * verb is `verb`, else `confirmText`, else the plain "Onayla". Without the glass design, or without a subject, it is today's label.
 */
export function confirmLabel(options: ConfirmOptions, cam: boolean, t: Translate): string {
  const plain = options.confirmText || t("common.confirm");
  const subject = options.subject ? shortSubject(options.subject) : "";
  if (!cam || !subject) return plain;
  return t("common.confirmNamed", { verb: options.verb || plain, subject });
}
