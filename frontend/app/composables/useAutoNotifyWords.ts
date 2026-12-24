import type { AutoNotifyLogRow, AutoNotifyRule } from "~/types/autonotify";
import { labelOf, shownStatus, splitOffset, type OffsetParts } from "~/utils/autonotify";

/**
 * The words of the automatic e-mails: server label keys (rule, record kind, anchor, audience, placeholder) with a
 * readable fallback, and the screens' own phrases.
 */
export function useAutoNotifyWords() {
  const { t, te } = useI18n();
  const i18n = { t: (key: string) => t(key), te: (key: string) => te(key) };

  const ruleLabel = (rule: Pick<AutoNotifyRule, "key" | "label_key">) => labelOf(i18n, rule.label_key, rule.key);
  const ruleDescription = (rule: Pick<AutoNotifyRule, "description_key">) =>
    rule.description_key && te(rule.description_key) ? t(rule.description_key) : "";
  const audienceLabel = (rule: Pick<AutoNotifyRule, "audience" | "audience_label_key">) => labelOf(i18n, rule.audience_label_key, rule.audience);
  const kindLabel = (recordKind: string, labelKey: string) => labelOf(i18n, labelKey, recordKind);
  const moduleLabel = (module: string | null) =>
    module === null ? t("autonotify.ui.coreModule") : labelOf(i18n, `modules.${module}`, module);
  const placeholderLabel = (key: string, labelKey: string) => labelOf(i18n, labelKey, key);
  const anchorLabel = (rule: Pick<AutoNotifyRule, "anchor" | "anchor_label_key">) => labelOf(i18n, rule.anchor_label_key, rule.anchor ?? "");

  /** "3 days before", "2 hours after", "at that time". */
  function amountText(parts: OffsetParts): string {
    if (!parts.amount) return t("autonotify.ui.when.atOnce");
    const amount = t(`autonotify.ui.units.${parts.unit}`, { n: parts.amount }, parts.amount);
    return t(`autonotify.ui.when.${parts.direction}`, { amount });
  }

  /** "Document expires: 3 days before" for timed rules; "When it happens" for the ones a module fires. */
  function whenText(rule: AutoNotifyRule, offsetMinutes = rule.offset_minutes): string {
    if (rule.trigger === "immediate" || offsetMinutes === null) {
      return t(rule.repeatable ? "autonotify.ui.when.eachChange" : "autonotify.ui.when.immediate");
    }
    return t("autonotify.ui.when.offset", { anchor: anchorLabel(rule), amount: amountText(splitOffset(offsetMinutes)) });
  }

  /** The allowed range of a timed rule ("14 days before – 1 hour before"). */
  function rangeText(rule: AutoNotifyRule): string {
    if (rule.min_offset_minutes === null || rule.max_offset_minutes === null) return "";
    return t("autonotify.ui.editor.range", {
      from: amountText(splitOffset(rule.min_offset_minutes)),
      to: amountText(splitOffset(rule.max_offset_minutes)),
    });
  }

  const statusLabel = (row: Pick<AutoNotifyLogRow, "status" | "delivery">) => t(`autonotify.ui.status.${shownStatus(row)}`);
  const reasonLabel = (reason: string) => (reason ? labelOf(i18n, `autonotify.ui.reason.${reason}`, reason) : "");

  return {
    ruleLabel, ruleDescription, audienceLabel, kindLabel, moduleLabel, placeholderLabel, anchorLabel, whenText, rangeText, amountText,
    statusLabel, reasonLabel,
  };
}
