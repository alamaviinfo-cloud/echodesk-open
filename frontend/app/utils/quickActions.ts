import { ClipboardPen, HandHeart, ListPlus, UserPlus, type LucideIcon } from "lucide-vue-next";
import { canOpenRule, type PageAccess, type PageRule } from "~/utils/pageRegistry";

export interface QuickAction extends PageRule {
  key: string;
  icon: LucideIcon;
  /** Tile title (i18n key). */
  labelKey: string;
  /** One line under the title (i18n key). */
  hintKey: string;
  to: string;
  /** Tile colour (icon circle), from the field-work palette. */
  tone: "primary" | "emerald" | "violet" | "rose";
}

/**
 * The "+" (quick add) sheet of the mobile tab bar: the field and daily jobs people start from a phone. Add or re-point
 * entries here; the sheet filters them by permission and module.
 */
export const QUICK_ACTIONS: QuickAction[] = [
  {
    key: "distribution", icon: HandHeart, labelKey: "mobile.quick.distribution", hintKey: "mobile.quick.distributionHint",
    to: "/quick/distribution", permission: "beneficiaries.distribute", module: "beneficiaries", tone: "emerald",
  },
  {
    key: "beneficiary", icon: UserPlus, labelKey: "mobile.quick.beneficiary", hintKey: "mobile.quick.beneficiaryHint",
    to: "/quick/beneficiary", permission: "beneficiaries.create", module: "beneficiaries", tone: "primary",
  },
  {
    key: "task", icon: ListPlus, labelKey: "mobile.quick.task", hintKey: "mobile.quick.taskHint",
    to: "/tasks/me?new=1", permission: "tasks.manage", tone: "rose",
  },
  // Field enumerators and staff answering an internal survey (the list shows only what I may fill).
  { key: "survey", icon: ClipboardPen, labelKey: "surveys.quick.label", hintKey: "surveys.quick.hint", to: "/surveys/collect", module: "surveys", tone: "violet" },
];

export function visibleQuickActions(access: PageAccess): QuickAction[] {
  return QUICK_ACTIONS.filter((action) => canOpenRule(action, access));
}

/** The registry entry a `/quick/<flow>` address belongs to. */
export function findQuickAction(flow: string): QuickAction | undefined {
  return QUICK_ACTIONS.find((action) => action.to === `/quick/${flow}`);
}
