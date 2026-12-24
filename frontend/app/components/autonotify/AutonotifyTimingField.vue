<script setup lang="ts">
import type { AutoNotifyRule } from "~/types/autonotify";
import { allowedDirections, joinOffset, offsetInRange, splitOffset, type OffsetParts, type OffsetUnit } from "~/utils/autonotify";
import { useAutoNotifyWords } from "~/composables/useAutoNotifyWords";

/** When a timed rule goes: an amount, a unit and before/after its anchor, kept inside the rule's allowed range. */
const props = defineProps<{ rule: AutoNotifyRule; modelValue: number; disabled?: boolean }>();
const emit = defineEmits<{ "update:modelValue": [minutes: number] }>();

const { t } = useI18n();
const words = useAutoNotifyWords();
// The person's own unit and direction stay as chosen (0 days before stays "before"); outside changes re-split.
const parts = ref<OffsetParts>(splitOffset(props.modelValue));
watch(() => props.modelValue, (minutes) => {
  if (minutes !== joinOffset(parts.value)) parts.value = splitOffset(minutes);
});
const units: OffsetUnit[] = ["days", "hours", "minutes"];
const unitOptions = computed(() => units.map((unit) => ({ value: unit, label: t(`autonotify.ui.units.${unit}Name`) })));
const directionOptions = computed(() =>
  allowedDirections(props.rule).map((direction) => ({ value: direction, label: t(`autonotify.ui.editor.${direction}`) })));
const anchor = computed(() => words.anchorLabel(props.rule));
const inRange = computed(() => offsetInRange(props.rule, props.modelValue));
/** The timing this one departs from: the organization's own for a record (`org_state`), else the built-in one. */
const baseline = computed(() => {
  const org = props.rule.scope ? props.rule.org_state : null;
  if (org && org.offset_minutes !== null) return t("autonotify.ui.editor.orgTiming", { when: words.amountText(splitOffset(org.offset_minutes)) });
  if (props.rule.default_offset_minutes === null) return "";
  return t("autonotify.ui.editor.defaultTiming", { when: words.amountText(splitOffset(props.rule.default_offset_minutes)) });
});

function change(next: Partial<OffsetParts>) {
  const merged = { ...parts.value, ...next };
  parts.value = { ...merged, amount: Math.max(0, Number(merged.amount) || 0) };
  emit("update:modelValue", joinOffset(parts.value));
}
</script>

<template>
  <fieldset class="space-y-v2-8" data-testid="autonotify-timing">
    <legend class="text-v2-body-sm font-v2-strong text-v2-strong">{{ t("autonotify.ui.editor.timing") }}</legend>
    <div class="flex flex-wrap items-center gap-v2-8">
      <span class="text-v2-body-sm text-v2-text">{{ t("autonotify.ui.editor.anchor", { anchor }) }}</span>
      <UiInput
        type="number"
        :model-value="parts.amount"
        :disabled="disabled"
        :aria-label="t('autonotify.ui.editor.amount')"
        :aria-invalid="!inRange || undefined"
        class="w-24"
        min="0"
        step="1"
        data-testid="autonotify-timing-amount"
        @update:model-value="(value: string) => change({ amount: Number(value) })"
      />
      <UiSelect
        :model-value="parts.unit"
        :options="unitOptions"
        :disabled="disabled"
        :aria-label="t('autonotify.ui.editor.unit')"
        class="w-auto"
        data-testid="autonotify-timing-unit"
        @update:model-value="(value: string) => change({ unit: value as OffsetUnit })"
      />
      <UiSelect
        :model-value="parts.direction"
        :options="directionOptions"
        :disabled="disabled || directionOptions.length < 2"
        :aria-label="t('autonotify.ui.editor.direction')"
        class="w-auto"
        data-testid="autonotify-timing-direction"
        @update:model-value="(value: string) => change({ direction: value as OffsetParts['direction'] })"
      />
    </div>
    <p class="text-v2-caption text-v2-muted">
      {{ words.rangeText(rule) }}<template v-if="baseline"> · <span data-testid="autonotify-timing-baseline">{{ baseline }}</span></template>
    </p>
    <p v-if="!inRange" class="text-v2-caption font-v2-strong text-v2-problem" role="alert" data-testid="autonotify-timing-error">
      {{ t("autonotify.ui.editor.outOfRange") }}
    </p>
  </fieldset>
</template>
