<script setup lang="ts">
import { computed } from "vue";
import type { EditForm } from "~/utils/orphanEdit";
import { ATTENDANCE, NOT_ATTENDING_REASONS, PERFORMANCE, SCHOOL_TYPES, choiceOptions } from "~/utils/orphans";

// School: whether the child goes, and then type, grade, attendance and how it goes; otherwise why not. The school's
// name is an identity field (`OrphanIdentityPanel`).
const form = defineModel<EditForm>("form", { required: true });

const { t } = useI18n();
const text = (key: string) => String(form.value[key] ?? "");
const set = (key: string, value: unknown) => (form.value[key] = value);
const school = computed({
  get: () => (form.value.attends_school === true ? "1" : form.value.attends_school === false ? "0" : ""),
  set: (value: string) => set("attends_school", value === "" ? null : value === "1"),
});
</script>

<template>
  <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2" data-testid="orphan-education-form">
    <UiFormField :label="t('orphans.fields.attends_school')">
      <UiSelect v-model="school" :placeholder="t('orphans.form.unknown')" :options="[{ value: '1', label: t('common.yes') }, { value: '0', label: t('common.no') }]" data-testid="edit-attends-school" />
    </UiFormField>
    <UiFormField v-if="school === '0'" :label="t('orphans.fields.not_attending_reason')">
      <UiSelect :model-value="text('not_attending_reason')" :placeholder="t('orphans.form.choose')" :options="choiceOptions(t, 'orphans.notAttending', NOT_ATTENDING_REASONS)" @update:model-value="set('not_attending_reason', $event)" />
    </UiFormField>
    <template v-if="school === '1'">
      <UiFormField :label="t('orphans.fields.school_type')">
        <UiSelect :model-value="text('school_type')" :placeholder="t('orphans.form.choose')" :options="choiceOptions(t, 'orphans.schoolTypes', SCHOOL_TYPES)" @update:model-value="set('school_type', $event)" />
      </UiFormField>
      <UiFormField :label="t('orphans.fields.grade')">
        <UiInput :model-value="text('grade')" maxlength="30" @update:model-value="set('grade', $event)" />
      </UiFormField>
      <UiFormField :label="t('orphans.fields.attendance')">
        <UiSelect :model-value="text('attendance')" :placeholder="t('orphans.form.choose')" :options="choiceOptions(t, 'orphans.attendance', ATTENDANCE)" @update:model-value="set('attendance', $event)" />
      </UiFormField>
      <UiFormField :label="t('orphans.fields.performance')">
        <UiSelect :model-value="text('performance')" :placeholder="t('orphans.form.choose')" :options="choiceOptions(t, 'orphans.performance', PERFORMANCE)" @update:model-value="set('performance', $event)" />
      </UiFormField>
    </template>
    <UiFormField :label="t('orphans.fields.extra_courses')">
      <UiInput :model-value="text('extra_courses')" maxlength="300" @update:model-value="set('extra_courses', $event)" />
    </UiFormField>
    <UiFormField :label="t('orphans.fields.school_costs')">
      <UiInput :model-value="text('school_costs')" maxlength="300" @update:model-value="set('school_costs', $event)" />
    </UiFormField>
    <UiFormField :label="t('orphans.fields.teacher_note')" class="sm:col-span-2">
      <UiTextarea :model-value="text('teacher_note')" :rows="3" maxlength="5000" @update:model-value="set('teacher_note', $event)" />
    </UiFormField>
  </div>
</template>
