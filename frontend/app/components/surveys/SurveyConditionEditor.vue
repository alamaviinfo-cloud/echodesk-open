<script setup lang="ts">
import { computed } from "vue";
import { Plus } from "lucide-vue-next";
import type { Condition, SimpleCondition, SurveyQuestion } from "~/types/surveys";
import SurveyConditionRow from "~/components/surveys/SurveyConditionRow.vue";
import { ALLOWED_OPS, conditionItems } from "~/utils/surveys/conditions";

/**
 * "Show only if…": always shown, one rule, or several joined with all (and) / any (or); at most 10 rules, one
 * level. Rules may only point at questions before this one (`earlier`).
 */
const props = defineProps<{ modelValue: Condition | null; earlier: SurveyQuestion[] }>();
const emit = defineEmits<{ "update:modelValue": [value: Condition | null] }>();
const { t } = useI18n();
type Mode = "none" | "single" | "all" | "any";
const MAX_RULES = 10;

const mode = computed<Mode>(() => {
  if (!props.modelValue) return "none";
  if ("all" in props.modelValue) return "all";
  if ("any" in props.modelValue) return "any";
  return "single";
});
const items = computed(() => (props.modelValue ? conditionItems(props.modelValue) : []));

function blankRule(): SimpleCondition {
  const last = props.earlier.at(-1);
  return last ? { question: last.key, op: ALLOWED_OPS[last.type].includes("answered") ? "answered" : ALLOWED_OPS[last.type][0]! } : { question: "", op: "answered" };
}
function build(next: Mode, rules: SimpleCondition[]): Condition | null {
  if (next === "none" || !rules.length) return null;
  if (next === "single") return rules[0]!;
  return next === "all" ? { all: rules } : { any: rules };
}
function setMode(next: Mode) {
  const rules = items.value.length ? items.value : [blankRule()];
  emit("update:modelValue", build(next, next === "single" ? rules.slice(0, 1) : rules));
}
function setRule(index: number, rule: SimpleCondition) {
  emit("update:modelValue", build(mode.value, items.value.map((r, i) => (i === index ? rule : r))));
}
function removeRule(index: number) {
  const rest = items.value.filter((_, i) => i !== index);
  emit("update:modelValue", build(rest.length === 1 ? "single" : mode.value, rest));
}
function addRule() {
  emit("update:modelValue", build(mode.value === "single" ? "all" : mode.value, [...items.value, blankRule()]));
}
</script>

<template>
  <div class="space-y-2" data-testid="survey-condition-editor">
    <p v-if="!earlier.length" class="text-xs text-muted-foreground">{{ t("surveys.builder.condition.noEarlier") }}</p>
    <template v-else>
      <label class="flex flex-wrap items-center gap-2 text-sm">
        <span class="font-medium">{{ t("surveys.builder.condition.label") }}</span>
        <select class="h-9 rounded-lg border border-input bg-background px-2 text-sm" :value="mode" data-testid="condition-mode" @change="setMode(($event.target as HTMLSelectElement).value as Mode)">
          <option v-for="item in ['none', 'single', 'all', 'any']" :key="item" :value="item">{{ t(`surveys.builder.condition.modes.${item}`) }}</option>
        </select>
      </label>
      <SurveyConditionRow
        v-for="(rule, index) in items"
        :key="index"
        :model-value="rule"
        :earlier="earlier"
        :removable="items.length > 1"
        @update:model-value="setRule(index, $event)"
        @remove="removeRule(index)"
      />
      <UiButton v-if="mode !== 'none' && items.length < MAX_RULES" size="sm" variant="ghost" type="button" data-testid="condition-add" @click="addRule">
        <Plus class="size-4" aria-hidden="true" /> {{ t("surveys.builder.condition.add") }}
      </UiButton>
    </template>
  </div>
</template>
