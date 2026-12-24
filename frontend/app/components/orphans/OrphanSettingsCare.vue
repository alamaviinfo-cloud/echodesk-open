<script setup lang="ts">
import type { SettingsDraft, SettingsField } from "~/utils/orphanSettings";
import { SETTINGS_LIMITS } from "~/utils/orphanSettings";

// Follow-up: how often a family is visited and reassessed.
defineProps<{ errors: Partial<Record<SettingsField, string>> }>();
const draft = defineModel<SettingsDraft>("draft", { required: true });

const { t } = useI18n();
const [visitMin, visitMax] = SETTINGS_LIMITS.visit_interval_months;
const [reassessMin, reassessMax] = SETTINGS_LIMITS.reassessment_interval_months;
</script>

<template>
  <UiSection :title="t('orphans.settings.care.title')" :description="t('orphans.settings.care.description')" data-testid="settings-care">
    <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2">
      <UiFormField :label="t('orphans.settings.care.visitInterval')" :hint="t('orphans.settings.care.visitIntervalHint')" :error="errors.visit_interval_months" required>
        <UiInput v-model="draft.visit_interval_months" type="number" inputmode="numeric" :min="visitMin" :max="visitMax" data-testid="settings-visit-interval" />
      </UiFormField>
      <UiFormField :label="t('orphans.settings.care.reassessment')" :hint="t('orphans.settings.care.reassessmentHint')" :error="errors.reassessment_interval_months" required>
        <UiInput v-model="draft.reassessment_interval_months" type="number" inputmode="numeric" :min="reassessMin" :max="reassessMax" data-testid="settings-reassessment" />
      </UiFormField>
    </div>
  </UiSection>
</template>
