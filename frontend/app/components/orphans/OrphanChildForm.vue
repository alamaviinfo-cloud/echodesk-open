<script setup lang="ts">
import type { EditForm } from "~/utils/orphanEdit";
import { GENDERS, choiceOptions } from "~/utils/orphans";

// The child's own record (name, gender, birth date — kept on the beneficiary) and the file's language fields.
const form = defineModel<EditForm>("form", { required: true });

const { t } = useI18n();
const text = (key: string) => String(form.value[key] ?? "");
const set = (key: string, value: unknown) => (form.value[key] = value);
const languages = () => (Array.isArray(form.value.languages) ? (form.value.languages as string[]) : []);
</script>

<template>
  <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2" data-testid="orphan-child-form">
    <UiFormField :label="t('orphans.fields.child_first_name')" required>
      <UiInput :model-value="text('child.first_name')" maxlength="150" autocomplete="off" data-testid="edit-first-name" @update:model-value="set('child.first_name', $event)" />
    </UiFormField>
    <UiFormField :label="t('orphans.fields.child_last_name')">
      <UiInput :model-value="text('child.last_name')" maxlength="150" autocomplete="off" @update:model-value="set('child.last_name', $event)" />
    </UiFormField>
    <UiFormField :label="t('orphans.fields.child_gender')">
      <UiSelect :model-value="text('child.gender')" :placeholder="t('orphans.form.choose')" :options="choiceOptions(t, 'orphans.genders', GENDERS)" @update:model-value="set('child.gender', $event)" />
    </UiFormField>
    <UiFormField :label="t('orphans.fields.child_date_of_birth')">
      <UiInput type="date" :model-value="text('child.date_of_birth')" @update:model-value="set('child.date_of_birth', $event)" />
    </UiFormField>
    <label class="flex min-h-10 items-center gap-v2-8 text-v2-body-sm sm:col-span-2">
      <input type="checkbox" class="size-4" :checked="!!form.birth_date_estimated" @change="set('birth_date_estimated', ($event.target as HTMLInputElement).checked)" />
      {{ t("orphans.fields.birth_date_estimated") }}
    </label>
    <UiFormField :label="t('orphans.fields.mother_tongue')">
      <UiInput :model-value="text('mother_tongue')" maxlength="60" @update:model-value="set('mother_tongue', $event)" />
    </UiFormField>
    <UiFormField :label="t('orphans.fields.languages')" :hint="t('orphans.form.languagesHint')">
      <UiTagInput :model-value="languages()" @update:model-value="set('languages', $event.slice(0, 10))" />
    </UiFormField>
  </div>
</template>
