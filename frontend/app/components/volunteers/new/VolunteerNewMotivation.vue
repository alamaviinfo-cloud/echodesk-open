<script setup lang="ts">
import { Plus } from "lucide-vue-next";
import type { VolunteerConsentState } from "~/components/volunteers/VolunteerConsents.vue";
import type { VolunteerNewModel } from "~/composables/useVolunteerNewForm";

/**
 * The new volunteer's "Interests, motivation and consents" section: interests, motivation, the internal note, one document
 * and the consents the staff record on the volunteer's behalf (the note and consents never go into the draft).
 */
const props = defineProps<{ model: VolunteerNewModel }>();

const { t } = useI18n();
const m = props.model;
const f = m.form;
const doc = m.documentDraft;
const canViewSensitive = computed(() => useCharity().hasPermission("volunteers.view_sensitive"));
const SUGGESTIONS = ["education", "healthcare", "logistics", "translation", "events", "outreach", "childcare", "elderly_care"];
// Interests are free-text tags, so suggestions are added in the UI language.
const suggestions = computed(() => SUGGESTIONS.map((key) => t(`volunteers.interest.${key}`)).filter((label) => !f.interests.includes(label)));
const DOC_CATEGORIES = ["resume", "id_copy", "background_check", "other"] as const;
const consents = computed<VolunteerConsentState>({
  get: () => ({
    agreed_code_of_conduct: f.agreed_code_of_conduct, agreed_data_privacy: f.agreed_data_privacy,
    agreed_photo_release: f.agreed_photo_release, agreed_terms: f.agreed_terms, consent_channel: f.consent_channel,
  }),
  set: (value) => Object.assign(f, value),
});
</script>

<template>
  <UiSection :title="t('volunteers.formSections.motivation')" :description="t('volunteers.newPage.notDrafted')">
    <div class="space-y-v2-16">
      <UiFormField :label="t('volunteers.interestsLabel')" :hint="t('volunteers.interestsHint')">
        <UiTagInput v-model="f.interests" :placeholder="t('volunteers.interestsPlaceholder')" />
      </UiFormField>
      <div v-if="suggestions.length">
        <p class="mb-v2-8 text-v2-caption text-v2-muted">{{ t("volunteers.suggestedInterests") }}</p>
        <div class="flex flex-wrap gap-v2-4">
          <button
            v-for="label in suggestions"
            :key="label"
            type="button"
            class="inline-flex items-center gap-v2-4 rounded-v2-md bg-v2-subtle px-v2-8 py-v2-4 text-v2-caption transition-colors hover:bg-v2-brand-soft"
            @click="f.interests = [...f.interests, label]"
          >
            <Plus class="size-3" aria-hidden="true" /> {{ label }}
          </button>
        </div>
      </div>
      <UiFormField :label="t('volunteers.motivation')"><UiTextarea v-model="f.motivation" :rows="4" /></UiFormField>
      <UiFormField :label="t('volunteers.previousExperience')"><UiTextarea v-model="f.previous_experience" :rows="3" /></UiFormField>
      <UiFormField v-if="canViewSensitive" :label="t('volunteers.notesInternal')" :hint="t('volunteers.notesInternalHint')">
        <UiTextarea v-model="f.notes_internal" :rows="2" data-testid="new-notes-internal" />
      </UiFormField>

      <div>
        <h3 class="mb-v2-8 text-v2-body-sm font-v2-strong">{{ t("volunteers.documents") }}</h3>
        <div class="grid grid-cols-1 items-end gap-v2-12 sm:grid-cols-2">
          <UiFormField :label="t('volunteers.docCategoryLabel')">
            <select v-model="doc.category" class="ui-select">
              <option v-for="c in DOC_CATEGORIES" :key="c" :value="c">{{ t(`volunteers.docCategory.${c}`) }}</option>
            </select>
          </UiFormField>
          <UiFormField :label="t('volunteers.docDescription')"><UiInput v-model="doc.description" /></UiFormField>
          <div class="sm:col-span-2">
            <UiFileUpload v-model="doc.file" accept=".pdf,image/jpeg,image/png,image/webp,.doc,.docx" :max-size-mb="10" />
          </div>
        </div>
      </div>

      <VolunteerConsents v-model="consents" :volunteer="null" :error="m.fieldError('agreements')" />
    </div>
  </UiSection>
</template>
