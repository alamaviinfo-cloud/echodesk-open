<script setup lang="ts">
import type { EditForm } from "~/utils/orphanEdit";

// The child as a person: hobbies, favourite subjects, talents, dream and their own words.
const form = defineModel<EditForm>("form", { required: true });

const { t } = useI18n();
const SHORT = ["hobbies", "favourite_subjects", "talents", "dream"] as const;
const text = (key: string) => String(form.value[key] ?? "");
const set = (key: string, value: unknown) => (form.value[key] = value);
</script>

<template>
  <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2" data-testid="orphan-personal-form">
    <UiFormField v-for="key in SHORT" :key="key" :label="t(`orphans.fields.${key}`)">
      <UiInput :model-value="text(key)" maxlength="300" :data-testid="`edit-${key}`" @update:model-value="set(key, $event)" />
    </UiFormField>
    <UiFormField :label="t('orphans.fields.own_words')" :hint="t('orphans.form.ownWordsHint')" class="sm:col-span-2">
      <UiTextarea :model-value="text('own_words')" :rows="3" maxlength="5000" @update:model-value="set('own_words', $event)" />
    </UiFormField>
  </div>
</template>
