<script setup lang="ts">
import { CHOICE_TYPES, type DraftField } from "~/utils/applicationForms";
import { dirOf, type FieldTexts, type Lang } from "~/utils/applicationTranslations";

// One question in another language: its wording, help text and each option's label (under the option it names).
// Fixed choices of a standard field (gender…) are labelled by the server in every language, so they are only shown.
const props = defineProps<{ field: DraftField; texts: FieldTexts; lang: Lang; index: number; fixed: boolean; incomplete: boolean }>();

const { t } = useI18n();
const dir = computed(() => dirOf(props.lang));
const choices = computed(() => CHOICE_TYPES.has(props.field.field_type));
const fixedLabel = (value: string) => props.texts.options[value] || t(`applications.choices.${props.field.maps_to}.${value}`);
</script>

<template>
  <li class="space-y-v2-8 rounded-v2-md border border-v2-border bg-v2-surface p-v2-12" data-testid="translation-field">
    <p class="text-v2-body-sm font-v2-strong">
      <span class="tabular-nums text-v2-muted">{{ index + 1 }}.</span> {{ field.label || t("applications.builder.untitled") }}
    </p>
    <UiFormField :label="t('applications.builder.question')">
      <UiInput v-model="texts.label" maxlength="200" :placeholder="field.label" :dir="dir" :lang="lang" data-testid="translation-label" />
    </UiFormField>
    <UiFormField v-if="field.help_text || texts.help_text" :label="t('applications.builder.help')" :hint="field.help_text">
      <UiInput v-model="texts.help_text" maxlength="300" :dir="dir" :lang="lang" data-testid="translation-help" />
    </UiFormField>
    <div v-if="choices && fixed" class="space-y-v2-4" data-testid="translation-fixed-options">
      <p class="text-v2-caption text-v2-muted">{{ t("applications.translations.fixedOptions") }}</p>
      <ul class="flex flex-wrap gap-v2-4">
        <li v-for="value in field.options" :key="value" class="rounded-full bg-v2-subtle px-v2-8 py-0.5 text-v2-caption" :dir="dir" :lang="lang">{{ fixedLabel(value) }}</li>
      </ul>
    </div>
    <fieldset v-else-if="choices && field.options.length" class="space-y-v2-8" data-testid="translation-options">
      <legend class="mb-v2-4 text-v2-body-sm font-v2-strong">{{ t("applications.builder.options") }}</legend>
      <label v-for="value in field.options" :key="value" class="grid gap-v2-4 sm:grid-cols-[minmax(0,12rem)_1fr] sm:items-center">
        <span class="truncate text-v2-body-sm text-v2-muted">{{ value }}</span>
        <UiInput
          :model-value="texts.options[value] ?? ''"
          maxlength="120"
          :dir="dir"
          :lang="lang"
          data-testid="translation-option"
          @update:model-value="texts.options[value] = $event"
        />
      </label>
      <p v-if="incomplete" class="text-v2-body-sm text-v2-problem" role="alert" data-testid="translation-options-error">{{ t("applications.translations.optionsIncomplete") }}</p>
    </fieldset>
  </li>
</template>
