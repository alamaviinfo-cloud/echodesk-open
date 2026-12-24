<script setup lang="ts">
import { computed } from "vue";
import type { SurveyPurpose } from "~/types/surveys";
import SurveyLocalizedInput from "~/components/surveys/SurveyLocalizedInput.vue";
import { RETENTION_MAX, RETENTION_MIN, type SettingsForm, type SettingsProblem } from "~/utils/surveys/settings";

/** The survey's texts and purpose, when it is open and how long responses are kept. */
const props = defineProps<{ form: SettingsForm; problems: Partial<Record<keyof SettingsForm, SettingsProblem>> }>();
const { t } = useI18n();
const orgTime = useOrgTime();
const PURPOSES: SurveyPurpose[] = ["needs_assessment", "satisfaction", "pdm", "internal", "other"];
const problem = (key: keyof SettingsForm) => (props.problems[key] ? t(`surveys.settings.problems.${props.problems[key]}`) : "");
const retention = computed({
  get: () => props.form.retention_days ?? "",
  set: (value: string | number) => (props.form.retention_days = value === "" ? null : Number(value)),
});
</script>

<template>
  <div class="space-y-4" data-testid="survey-settings-links">
    <section class="space-y-3 rounded-card border border-border bg-card p-4">
      <SurveyLocalizedInput v-model="form.title" :label="t('surveys.settings.title')" :maxlength="200" required :error="problem('title')" />
      <SurveyLocalizedInput v-model="form.description" :label="t('surveys.settings.description')" multiline :maxlength="2000" />
      <SurveyLocalizedInput v-model="form.thank_you" :label="t('surveys.settings.thankYou')" multiline :maxlength="1000" />
      <UiFormField :label="t('surveys.purpose')">
        <UiSelect v-model="form.purpose" :options="PURPOSES.map((p) => ({ value: p, label: t(`surveys.purposes.${p}`) }))" />
      </UiFormField>
    </section>

    <section class="grid gap-3 rounded-card border border-border bg-card p-4 sm:grid-cols-2">
      <UiFormField :label="t('surveys.settings.opensAt')">
        <UiInput v-model="form.opens_at" type="datetime-local" />
      </UiFormField>
      <UiFormField :label="t('surveys.settings.closesAt')" :error="problem('closes_at')">
        <UiInput v-model="form.closes_at" type="datetime-local" />
      </UiFormField>
      <p class="text-v2-caption text-v2-muted sm:col-span-2" data-testid="survey-zone-note">{{ t("surveys.settings.zoneNote", { zone: orgTime.label.value }) }}</p>
      <UiFormField :label="t('surveys.settings.retention')" :hint="t('surveys.settings.retentionHint', { min: RETENTION_MIN, max: RETENTION_MAX })" :error="problem('retention_days')" class="sm:col-span-2">
        <UiInput v-model="retention" type="number" :min="RETENTION_MIN" :max="RETENTION_MAX" class="max-w-[10rem]" data-testid="survey-retention" />
      </UiFormField>
    </section>
  </div>
</template>
