import type { Component } from "vue";
import { Archive, CircleAlert, CircleCheck, CircleDot, Clock, PencilLine, Star } from "lucide-vue-next";
import { STATUS_FAMILIES } from "../../theme/tokensV2";

/**
 * The status vocabulary: every status of every module maps to one of seven
 * families, so the same meaning always looks the same. A badge always shows the word and the family's icon;
 * colour never carries the meaning alone. Lime, teal, violet and rose are not status colours.
 */
export type StatusFamily = (typeof STATUS_FAMILIES)[number];
export { STATUS_FAMILIES };

/** `UiBadge`'s variants:the plain badge's colours. */
export type BadgeVariant = "default" | "primary" | "info" | "success" | "warning" | "danger";

export interface StatusFamilyStyle {
  /** What the family means, for docs and reviews (not shown). */
  meaning: string;
  icon: Component;
  /** Token classes of the v2 badge (theme/tokensV2.ts → appearance.css `--v2-*`). */
  classes: string;
}

export const STATUS_FAMILY_STYLE: Record<StatusFamily, StatusFamilyStyle> = {
  draft: { meaning: "not started / draft", icon: PencilLine, classes: "bg-v2-draft-surface text-v2-draft border-v2-draft-border" },
  waiting: { meaning: "someone has to act", icon: Clock, classes: "bg-v2-waiting-surface text-v2-waiting border-v2-waiting-border" },
  active: { meaning: "running / open", icon: CircleDot, classes: "bg-v2-active-surface text-v2-active border-v2-active-border" },
  done: { meaning: "finished well", icon: CircleCheck, classes: "bg-v2-done-surface text-v2-done border-v2-done-border" },
  problem: { meaning: "attention: late, rejected, suspended", icon: CircleAlert, classes: "bg-v2-problem-surface text-v2-problem border-v2-problem-border" },
  closed: { meaning: "over, no longer relevant", icon: Archive, classes: "bg-v2-closed-surface text-v2-closed border-v2-closed-border border-dashed" },
  brand: { meaning: "special emphasis (rare)", icon: Star, classes: "bg-v2-brand-status-surface text-v2-brand-status border-v2-brand-status-border" },
};

/** A module's family for one status; an unknown status reads as a draft (neutral), like today's default badge. */
export function familyOf(map: Readonly<Record<string, StatusFamily>>, status: string | null | undefined): StatusFamily {
  return (status != null && Object.prototype.hasOwnProperty.call(map, status) ? map[status] : undefined) ?? "draft";
}
