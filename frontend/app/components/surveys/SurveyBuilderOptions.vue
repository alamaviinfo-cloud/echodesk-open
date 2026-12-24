<script setup lang="ts">
import { ArrowDown, ArrowUp, Plus, X } from "lucide-vue-next";
import type { SurveyOption } from "~/types/surveys";
import { moveItem, nextOptionValue } from "~/utils/surveys/builder";
import { setText, useBuilder } from "~/utils/surveys/builderContext";

/** The answer options of a choice question (2–100): label per language; the stored value never changes. */
const props = defineProps<{ options: SurveyOption[] }>();
const { t } = useI18n();
const builder = useBuilder();
const MAX = 100;

function add() {
  if (props.options.length < MAX) props.options.push({ value: nextOptionValue(props.options), label: {} });
}
const label = (option: SurveyOption) => option.label[builder.editLang.value] ?? "";
const placeholder = (option: SurveyOption) => (builder.editLang.value === builder.defaultLang.value ? "" : option.label[builder.defaultLang.value] ?? "");
</script>

<template>
  <fieldset class="space-y-1.5" data-testid="survey-options">
    <legend class="mb-1 text-xs font-medium text-muted-foreground">{{ t("surveys.builder.options") }} <span class="rounded bg-surface-muted px-1 text-[11px] uppercase">{{ builder.editLang.value }}</span></legend>
    <div v-for="(option, index) in options" :key="option.value" class="flex items-center gap-1.5">
      <span class="w-6 shrink-0 text-end text-xs tabular-nums text-muted-foreground">{{ index + 1 }}</span>
      <input
        type="text"
        maxlength="200"
        class="h-10 min-w-0 flex-1 rounded-lg border border-input bg-background px-3 text-sm"
        :value="label(option)"
        :placeholder="placeholder(option)"
        :dir="builder.editLang.value === 'ar' ? 'rtl' : 'auto'"
        :aria-label="t('surveys.builder.optionLabel', { n: index + 1 })"
        data-testid="survey-option-input"
        @input="option.label = setText(option.label, builder.editLang.value, ($event.target as HTMLInputElement).value)"
      >
      <UiIconButton size="sm" :label="t('surveys.builder.moveUp')" :disabled="index === 0" @click="moveItem(options, index, -1)"><ArrowUp class="size-4" /></UiIconButton>
      <UiIconButton size="sm" :label="t('surveys.builder.moveDown')" :disabled="index === options.length - 1" @click="moveItem(options, index, 1)"><ArrowDown class="size-4" /></UiIconButton>
      <UiIconButton size="sm" :label="t('surveys.builder.removeOption')" :disabled="options.length <= 2" @click="options.splice(index, 1)"><X class="size-4" /></UiIconButton>
    </div>
    <UiButton v-if="options.length < MAX" size="sm" variant="ghost" type="button" data-testid="survey-option-add" @click="add">
      <Plus class="size-4" aria-hidden="true" /> {{ t("surveys.builder.addOption") }}
    </UiButton>
  </fieldset>
</template>
