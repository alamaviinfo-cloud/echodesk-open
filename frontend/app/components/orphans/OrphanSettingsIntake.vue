<script setup lang="ts">
import type { SettingsDraft, SettingsField } from "~/utils/orphanSettings";
import { SETTINGS_LIMITS } from "~/utils/orphanSettings";
import { ORPHAN_CLASSES, choiceOptions } from "~/utils/orphans";

// Who the programme takes in: the accepted classes (at least one) and the age range at intake.
defineProps<{ errors: Partial<Record<SettingsField, string>> }>();
const draft = defineModel<SettingsDraft>("draft", { required: true });

const { t } = useI18n();
const [minAge, maxAge] = SETTINGS_LIMITS.intake_max_age;
</script>

<template>
  <UiSection :title="t('orphans.settings.intake.title')" :description="t('orphans.settings.intake.description')" data-testid="settings-intake">
    <div class="space-y-v2-16">
      <UiFormField :label="t('orphans.settings.intake.classes')" :hint="t('orphans.settings.intake.classesHint')" :error="errors.accepted_classes" required>
        <div data-testid="settings-classes">
          <UiCheckboxGroup v-model="draft.accepted_classes" :options="choiceOptions(t, 'orphans.classes', ORPHAN_CLASSES)" />
        </div>
      </UiFormField>
      <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2">
        <UiFormField :label="t('orphans.settings.intake.minAge')" :error="errors.intake_min_age" required>
          <UiInput v-model="draft.intake_min_age" type="number" inputmode="numeric" :min="minAge" :max="maxAge" data-testid="settings-intake-min" />
        </UiFormField>
        <UiFormField :label="t('orphans.settings.intake.maxAge')" :hint="t('orphans.settings.intake.ageHint')" :error="errors.intake_max_age" required>
          <UiInput v-model="draft.intake_max_age" type="number" inputmode="numeric" :min="minAge" :max="maxAge" data-testid="settings-intake-max" />
        </UiFormField>
      </div>
    </div>
  </UiSection>
</template>
