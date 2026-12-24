<script setup lang="ts">
import { FUNCTION_DOMAINS, FUNCTION_LEVELS, GENERAL_HEALTH, VACCINATION, choiceOptions } from "~/utils/orphans";

// The health fields. Functioning: one answer per domain (no difficulty … cannot do it), never a diagnosis.
const form = defineModel<Record<string, unknown>>("form", { required: true });

const { t } = useI18n();
const text = (key: string) => String(form.value[key] ?? "");
const set = (key: string, value: unknown) => (form.value[key] = value);
const functioning = () => (form.value.functioning ?? {}) as Record<string, string>;
const setLevel = (domain: string, level: string) => set("functioning", { ...functioning(), [domain]: level });
const LONG = ["psychosocial_note", "referrals"] as const;
</script>

<template>
  <div class="space-y-v2-16" data-testid="orphan-health-form">
    <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2">
      <UiFormField :label="t('orphans.health.fields.general_health')">
        <UiSelect :model-value="text('general_health')" :placeholder="t('orphans.form.choose')" :options="choiceOptions(t, 'orphans.health.general', GENERAL_HEALTH)" @update:model-value="set('general_health', $event)" />
      </UiFormField>
      <UiFormField :label="t('orphans.health.fields.vaccination')">
        <UiSelect :model-value="text('vaccination')" :placeholder="t('orphans.form.choose')" :options="choiceOptions(t, 'orphans.health.vaccination', VACCINATION)" @update:model-value="set('vaccination', $event)" />
      </UiFormField>
      <UiFormField :label="t('orphans.health.fields.chronic_illness')">
        <UiInput :model-value="text('chronic_illness')" maxlength="300" @update:model-value="set('chronic_illness', $event)" />
      </UiFormField>
      <UiFormField :label="t('orphans.health.fields.medication')">
        <UiInput :model-value="text('medication')" maxlength="300" @update:model-value="set('medication', $event)" />
      </UiFormField>
      <UiFormField :label="t('orphans.health.fields.last_checkup')">
        <UiInput type="date" :model-value="text('last_checkup')" @update:model-value="set('last_checkup', $event)" />
      </UiFormField>
      <div class="grid grid-cols-2 gap-v2-12">
        <UiFormField :label="t('orphans.health.fields.height_cm')">
          <UiInput type="number" inputmode="numeric" min="20" max="250" :model-value="text('height_cm')" @update:model-value="set('height_cm', $event)" />
        </UiFormField>
        <UiFormField :label="t('orphans.health.fields.weight_kg')">
          <UiInput type="number" inputmode="decimal" min="1" max="300" step="0.1" :model-value="text('weight_kg')" @update:model-value="set('weight_kg', $event)" />
        </UiFormField>
      </div>
    </div>
    <fieldset class="space-y-v2-8">
      <legend class="mb-v2-8 text-v2-body font-v2-strong">{{ t("orphans.health.fields.functioning") }}</legend>
      <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2">
        <UiFormField v-for="domain in FUNCTION_DOMAINS" :key="domain" :label="t(`orphans.health.domains.${domain}`)">
          <UiSelect :model-value="functioning()[domain] ?? ''" :placeholder="t('orphans.form.unknown')" :options="choiceOptions(t, 'orphans.health.levels', FUNCTION_LEVELS)" :data-testid="`function-${domain}`" @update:model-value="setLevel(domain, $event)" />
        </UiFormField>
      </div>
    </fieldset>
    <UiFormField v-for="key in LONG" :key="key" :label="t(`orphans.health.fields.${key}`)">
      <UiTextarea :model-value="text(key)" :rows="3" maxlength="5000" @update:model-value="set(key, $event)" />
    </UiFormField>
    <UiFormField :label="t('orphans.health.fields.caregiver_health')" :hint="t('orphans.health.caregiverHint')">
      <UiInput :model-value="text('caregiver_health')" maxlength="300" @update:model-value="set('caregiver_health', $event)" />
    </UiFormField>
  </div>
</template>
