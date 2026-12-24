<script setup lang="ts">
import { computed } from "vue";
import type { SettingsDraft, SettingsField } from "~/utils/orphanSettings";
import { SETTINGS_LIMITS, WEIGHT_LIMITS, weightTotal } from "~/utils/orphanSettings";
import { SCORE_CRITERIA } from "~/utils/orphanWorkflow";

// The priority score's five weights and the waiting points. The score only orders the waiting list — accept or
// reject is never decided by it; saving recomputes every file's score on the server.
defineProps<{ errors: Partial<Record<SettingsField, string>> }>();
const draft = defineModel<SettingsDraft>("draft", { required: true });

const { t } = useI18n();
const fmt = useFormat();
const [weightMin, weightMax] = WEIGHT_LIMITS;
const [perMonthMin, perMonthMax] = SETTINGS_LIMITS.waiting_points_per_month;
const [maxMin, maxMax] = SETTINGS_LIMITS.waiting_points_max;
const total = computed(() => weightTotal(draft.value));
</script>

<template>
  <UiSection :title="t('orphans.settings.score.title')" :description="t('orphans.settings.score.description')" data-testid="settings-score">
    <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2 lg:grid-cols-3">
      <UiFormField
        v-for="key in SCORE_CRITERIA"
        :key="key"
        :label="t(`orphans.score.criteria.${key}`)"
        :hint="t('orphans.settings.score.weightHint')"
        :error="errors[`score_weights.${key}` as const]"
        required
      >
        <UiInput v-model="draft.score_weights[key]" type="number" inputmode="numeric" :min="weightMin" :max="weightMax" :data-testid="`settings-weight-${key}`" />
      </UiFormField>
    </div>
    <p class="mt-v2-8 text-v2-body-sm text-v2-muted tabular-nums" data-testid="settings-weight-total">{{ t("orphans.settings.score.total", { n: fmt.number(total) }) }}</p>
    <div class="mt-v2-16 grid grid-cols-1 gap-v2-12 sm:grid-cols-2">
      <UiFormField :label="t('orphans.settings.score.waitingPerMonth')" :hint="t('orphans.settings.score.waitingPerMonthHint')" :error="errors.waiting_points_per_month" required>
        <UiInput v-model="draft.waiting_points_per_month" type="number" inputmode="numeric" :min="perMonthMin" :max="perMonthMax" data-testid="settings-waiting-per-month" />
      </UiFormField>
      <UiFormField :label="t('orphans.settings.score.waitingMax')" :hint="t('orphans.settings.score.waitingMaxHint')" :error="errors.waiting_points_max" required>
        <UiInput v-model="draft.waiting_points_max" type="number" inputmode="numeric" :min="maxMin" :max="maxMax" data-testid="settings-waiting-max" />
      </UiFormField>
    </div>
    <p class="mt-v2-8 text-v2-body-sm text-v2-muted" role="note">{{ t("orphans.settings.score.recompute") }}</p>
  </UiSection>
</template>
