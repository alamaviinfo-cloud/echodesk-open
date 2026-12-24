<script setup lang="ts">
import { computed } from "vue";
import { X } from "lucide-vue-next";
import type { ConditionOp, ConditionValue, SimpleCondition, SurveyQuestion } from "~/types/surveys";
import { ALLOWED_OPS } from "~/utils/surveys/conditions";
import { hasOptions } from "~/utils/surveys/builder";
import { questionLabel, useBuilder } from "~/utils/surveys/builderContext";
import { localized } from "~/utils/surveys/text";

/** One rule: an earlier question, an operator valid for its type and a value input matching that type. */
const props = defineProps<{ modelValue: SimpleCondition; earlier: SurveyQuestion[]; removable?: boolean }>();
const emit = defineEmits<{ "update:modelValue": [value: SimpleCondition]; remove: [] }>();
const { t } = useI18n();
const builder = useBuilder();
const target = computed(() => props.earlier.find((q) => q.key === props.modelValue.question) ?? null);
const ops = computed(() => (target.value ? ALLOWED_OPS[target.value.type] : []));
const op = computed(() => props.modelValue.op);
const optionLabel = (label: SurveyQuestion["options"][number]["label"]) => localized(label, builder.editLang.value, builder.defaultLang.value);

/** What the value input is for a question type and operator. */
function kindFor(question: SurveyQuestion | null, operator: ConditionOp): string {
  if (!question || operator === "answered" || operator === "not_answered") return "none";
  if (question.type === "likert" && ["gt", "gte", "lt", "lte"].includes(operator)) return "position";
  if (hasOptions(question.type)) return operator === "in" || operator === "not_in" ? "options" : "option";
  if (question.type === "yes_no") return "boolean";
  if (question.type === "number" || question.type === "rating") return "number";
  if (question.type === "date") return "date";
  return "text";
}
const valueKind = computed(() => kindFor(target.value, op.value));

function defaultValue(kind: string, question: SurveyQuestion | null): ConditionValue | undefined {
  if (kind === "none") return undefined;
  if (kind === "options") return [];
  if (kind === "boolean") return true;
  if (kind === "option") return question?.options[0]?.value ?? "";
  if (kind === "position") return 1;
  return kind === "number" ? null : "";
}

function emitCondition(next: SimpleCondition) {
  const clean: SimpleCondition = { ...next };
  if (clean.value === undefined) delete clean.value;
  emit("update:modelValue", clean);
}
const emitWith = (patch: Partial<SimpleCondition>) => emitCondition({ ...props.modelValue, ...patch });
function setQuestion(key: string) {
  const question = props.earlier.find((q) => q.key === key) ?? null;
  const first: ConditionOp = question ? ALLOWED_OPS[question.type][0]! : "answered";
  emitCondition({ question: key, op: first, value: defaultValue(kindFor(question, first), question) });
}
function setOp(next: ConditionOp) {
  const kind = kindFor(target.value, next);
  const value = kind === valueKind.value ? props.modelValue.value : defaultValue(kind, target.value);
  emitCondition({ ...props.modelValue, op: next, value });
}
function toggleOption(value: string) {
  const list = Array.isArray(props.modelValue.value) ? props.modelValue.value : [];
  emitWith({ value: list.includes(value) ? list.filter((v) => v !== value) : [...list, value] });
}
const field = "h-10 rounded-lg border border-input bg-background px-2 text-sm";
</script>

<template>
  <div class="flex flex-wrap items-start gap-2 rounded-lg bg-surface-muted p-2" data-testid="survey-condition-row">
    <select :class="[field, 'min-w-0 flex-1 basis-48']" :value="modelValue.question" :aria-label="t('surveys.builder.condition.question')" data-testid="condition-question" @change="setQuestion(($event.target as HTMLSelectElement).value)">
      <option value="" disabled>{{ t("surveys.builder.condition.pickQuestion") }}</option>
      <option v-for="(question, index) in earlier" :key="question.key" :value="question.key">{{ questionLabel(question, index, builder.editLang.value, builder.defaultLang.value) }}</option>
    </select>
    <select v-if="target" :class="field" :value="op" :aria-label="t('surveys.builder.condition.op')" data-testid="condition-op" @change="setOp(($event.target as HTMLSelectElement).value as ConditionOp)">
      <option v-for="item in ops" :key="item" :value="item">{{ t(`surveys.builder.ops.${item}`) }}</option>
    </select>
    <template v-if="target">
      <select v-if="valueKind === 'option'" :class="field" :value="String(modelValue.value ?? '')" :aria-label="t('surveys.builder.condition.value')" @change="emitWith({ value: ($event.target as HTMLSelectElement).value })">
        <option v-for="option in target.options" :key="option.value" :value="option.value">{{ optionLabel(option.label) }}</option>
      </select>
      <select v-else-if="valueKind === 'position'" :class="field" :value="Number(modelValue.value ?? 1)" :aria-label="t('surveys.builder.condition.value')" @change="emitWith({ value: Number(($event.target as HTMLSelectElement).value) })">
        <option v-for="(option, index) in target.options" :key="option.value" :value="index + 1">{{ index + 1 }} · {{ optionLabel(option.label) }}</option>
      </select>
      <select v-else-if="valueKind === 'boolean'" :class="field" :value="String(modelValue.value)" :aria-label="t('surveys.builder.condition.value')" @change="emitWith({ value: ($event.target as HTMLSelectElement).value === 'true' })">
        <option value="true">{{ t("surveys.renderer.yes") }}</option>
        <option value="false">{{ t("surveys.renderer.no") }}</option>
      </select>
      <input v-else-if="valueKind === 'number'" type="number" step="any" :class="[field, 'w-28']" :value="modelValue.value ?? ''" :aria-label="t('surveys.builder.condition.value')" @input="emitWith({ value: ($event.target as HTMLInputElement).value === '' ? null : Number(($event.target as HTMLInputElement).value) })">
      <input v-else-if="valueKind === 'date'" type="date" :class="field" :value="modelValue.value ?? ''" :aria-label="t('surveys.builder.condition.value')" @input="emitWith({ value: ($event.target as HTMLInputElement).value })">
      <input v-else-if="valueKind === 'text'" type="text" :class="[field, 'min-w-0 flex-1']" :value="modelValue.value ?? ''" :aria-label="t('surveys.builder.condition.value')" @input="emitWith({ value: ($event.target as HTMLInputElement).value })">
      <div v-else-if="valueKind === 'options'" class="flex w-full flex-wrap gap-1.5" role="group" :aria-label="t('surveys.builder.condition.value')">
        <label v-for="option in target.options" :key="option.value" class="inline-flex min-h-9 items-center gap-1.5 rounded-md border border-border bg-background px-2 text-sm">
          <input type="checkbox" class="size-4 accent-primary-600" :checked="Array.isArray(modelValue.value) && modelValue.value.includes(option.value)" @change="toggleOption(option.value)"> {{ optionLabel(option.label) }}
        </label>
      </div>
    </template>
    <UiIconButton v-if="removable" size="sm" :label="t('surveys.builder.condition.remove')" @click="emit('remove')"><X class="size-4" /></UiIconButton>
  </div>
</template>
