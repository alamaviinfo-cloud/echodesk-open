<script setup lang="ts">
import type { VolunteerNewModel } from "~/composables/useVolunteerNewForm";
import { latestAdultBirthDate } from "~/utils/volunteerAge";

/** The new volunteer's "Kimlik" section: name, contact, date of birth (18 and over), type and photo. */
const props = defineProps<{ model: VolunteerNewModel }>();

const { t } = useI18n();
const m = props.model;
const f = m.form;
const maxBirthDate = latestAdultBirthDate();
const GENDERS = ["male", "female", "other", "prefer_not_to_say"] as const;
const genderKey = (g: string) => `volunteers.gender${g.split("_").map((w) => w[0]!.toUpperCase() + w.slice(1)).join("")}`;
const TYPES = ["continuous", "project_based", "seasonal", "event_based"] as const;
</script>

<template>
  <UiSection :title="t('volunteers.formSections.identity')" flush>
    <div class="space-y-v2-12">
      <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2">
        <UiFormField :label="t('volunteers.firstName')" required :error="m.fieldError('first_name')">
          <UiInput v-model="f.first_name" autocomplete="given-name" data-testid="new-first-name" />
        </UiFormField>
        <UiFormField :label="t('volunteers.lastName')" required :error="m.fieldError('last_name')">
          <UiInput v-model="f.last_name" autocomplete="family-name" data-testid="new-last-name" />
        </UiFormField>
        <UiFormField :label="t('volunteers.email')" required :error="m.fieldError('email')">
          <UiInput v-model="f.email" type="email" autocomplete="email" data-testid="new-email" />
        </UiFormField>
        <UiFormField :label="t('volunteers.phone')">
          <UiInput v-model="f.phone" type="tel" autocomplete="tel" />
        </UiFormField>
        <UiFormField :label="t('volunteers.dateOfBirth')" :error="m.fieldError('date_of_birth')">
          <UiInput v-model="f.date_of_birth" type="date" :max="maxBirthDate" data-testid="new-dob" />
        </UiFormField>
        <UiFormField :label="t('volunteers.gender')">
          <select v-model="f.gender" class="ui-select">
            <option value="">—</option>
            <option v-for="g in GENDERS" :key="g" :value="g">{{ t(genderKey(g)) }}</option>
          </select>
        </UiFormField>
      </div>
      <UiFormField :label="t('volunteers.volunteerType')" :hint="t('volunteers.volunteerTypeHint')">
        <select v-model="f.volunteer_type" class="ui-select">
          <option v-for="type in TYPES" :key="type" :value="type">{{ t(`volunteers.type.${type}`) }} — {{ t(`volunteers.typeHelp.${type}`) }}</option>
        </select>
      </UiFormField>
      <UiFormField :label="t('volunteers.photo')" :hint="t('volunteers.photoHint')">
        <UiFileUpload v-model="m.photo.value" accept="image/jpeg,image/png,image/webp" :max-size-mb="5" />
      </UiFormField>
    </div>
  </UiSection>
</template>
