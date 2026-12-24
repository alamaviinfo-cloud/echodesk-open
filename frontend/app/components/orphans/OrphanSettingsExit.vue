<script setup lang="ts">
import { computed, useId } from "vue";
import type { SettingsDraft, SettingsField } from "~/utils/orphanSettings";
import { FIQH_NOTE_MAX, SETTINGS_LIMITS, daysInMonth } from "~/utils/orphanSettings";

// When support ends (the exit age, optionally at the end of that school year) and the fiqh age limit with its note.
defineProps<{ errors: Partial<Record<SettingsField, string>> }>();
const draft = defineModel<SettingsDraft>("draft", { required: true });

const { t } = useI18n();
const fmt = useFormat();
const switchTitle = useId();
const switchHint = useId();
const [exitMin, exitMax] = SETTINGS_LIMITS.exit_age;
const [fiqhMin, fiqhMax] = SETTINGS_LIMITS.fiqh_age_limit;

const monthOptions = computed(() => {
  const names = new Intl.DateTimeFormat(fmt.tag.value, { month: "long" });
  return Array.from({ length: 12 }, (_, i) => ({ value: String(i + 1), label: names.format(new Date(2027, i, 1)) }));
});
const dayOptions = computed(() =>
  Array.from({ length: daysInMonth(Number(draft.value.school_year_end_month)) }, (_, i) => ({ value: String(i + 1), label: String(i + 1) })));

// A shorter month keeps the day inside it (31 → 30 for June).
const month = computed({
  get: () => draft.value.school_year_end_month,
  set: (value: string) => {
    draft.value.school_year_end_month = value;
    const last = daysInMonth(Number(value));
    if (Number(draft.value.school_year_end_day) > last) draft.value.school_year_end_day = String(last);
  },
});

function toggleSchoolYear(event: Event) {
  draft.value.exit_at_school_year_end = (event.target as HTMLInputElement).checked;
}
</script>

<template>
  <UiSection :title="t('orphans.settings.exit.title')" :description="t('orphans.settings.exit.description')" data-testid="settings-exit">
    <div class="space-y-v2-16">
      <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2">
        <UiFormField :label="t('orphans.settings.exit.exitAge')" :error="errors.exit_age" required>
          <UiInput v-model="draft.exit_age" type="number" inputmode="numeric" :min="exitMin" :max="exitMax" data-testid="settings-exit-age" />
        </UiFormField>
      </div>
      <label class="flex items-start gap-v2-12 rounded-v2-md border border-v2-border p-v2-12">
        <UiSwitch :checked="draft.exit_at_school_year_end" :labelledby="switchTitle" :describedby="switchHint" testid="settings-school-year" @change="toggleSchoolYear" />
        <span class="min-w-0">
          <span :id="switchTitle" class="block text-v2-body font-v2-strong text-v2-strong">{{ t("orphans.settings.exit.schoolYear") }}</span>
          <span :id="switchHint" class="block text-v2-body-sm text-v2-muted">{{ t("orphans.settings.exit.schoolYearHint") }}</span>
        </span>
      </label>
      <div v-if="draft.exit_at_school_year_end" class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2" data-testid="settings-school-year-end">
        <UiFormField :label="t('orphans.settings.exit.endMonth')">
          <UiSelect v-model="month" :options="monthOptions" data-testid="settings-end-month" />
        </UiFormField>
        <UiFormField :label="t('orphans.settings.exit.endDay')" :error="errors.school_year_end_day">
          <UiSelect v-model="draft.school_year_end_day" :options="dayOptions" data-testid="settings-end-day" />
        </UiFormField>
      </div>
      <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2">
        <UiFormField :label="t('orphans.settings.exit.fiqhLimit')" :hint="t('orphans.settings.exit.fiqhLimitHint')" :error="errors.fiqh_age_limit">
          <UiInput
            v-model="draft.fiqh_age_limit"
            type="number"
            inputmode="numeric"
            :min="fiqhMin"
            :max="fiqhMax"
            :placeholder="t('orphans.settings.exit.fiqhNone')"
            data-testid="settings-fiqh-limit"
          />
        </UiFormField>
      </div>
      <UiFormField :label="t('orphans.settings.exit.fiqhNote')" :hint="t('orphans.settings.exit.fiqhNoteHint')" :error="errors.fiqh_note">
        <UiTextarea v-model="draft.fiqh_note" :rows="2" :maxlength="FIQH_NOTE_MAX" data-testid="settings-fiqh-note" />
      </UiFormField>
    </div>
  </UiSection>
</template>
