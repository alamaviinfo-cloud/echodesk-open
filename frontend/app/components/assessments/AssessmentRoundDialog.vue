<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue";
import type { AssessmentRound, NeedKey, RoundIn, RoundStatus } from "~/types/assessments";
import { useAssessmentsApi } from "~/composables/useAssessmentsApi";
import { CHOICES, NEED_KEYS } from "~/utils/assessments/choices";

/**
 * Create or edit a round: its code prefix (HHA gives HHA-001; fixed once made), dates, status and a target per need
 * filter (the year's goals the needs map measures against).
 */
const props = defineProps<{ open: boolean; round: AssessmentRound | null }>();
const emit = defineEmits<{ close: []; saved: [round: AssessmentRound] }>();
const { t } = useI18n();
const toast = useToast();
const assessments = useAssessmentsApi();
const saving = ref(false);
const error = ref("");
const form = reactive({
  name: "", code_prefix: "", country: "", region: "", starts_on: "", ends_on: "", status: "active" as RoundStatus,
  description: "", targets: {} as Partial<Record<NeedKey, string>>,
});
const PREFIX = /^[A-Z][A-Z0-9]{1,9}$/;
const prefixOk = computed(() => !!props.round || PREFIX.test(form.code_prefix.trim().toUpperCase()));
const datesOk = computed(() => !form.starts_on || !form.ends_on || form.ends_on >= form.starts_on);
const valid = computed(() => !!form.name.trim() && prefixOk.value && datesOk.value);
// The prefix's rule shows once the field was left or a save was tried, not on an empty form that was just opened.
const prefixTouched = ref(false);
const submitted = ref(false);
const prefixError = computed(() => (!prefixOk.value && (prefixTouched.value || submitted.value) ? t("errors.error.assessments.invalid_prefix") : undefined));

watch(() => props.open, (open) => {
  if (!open) return;
  const r = props.round;
  error.value = "";
  prefixTouched.value = false;
  submitted.value = false;
  Object.assign(form, {
    name: r?.name ?? "", code_prefix: r?.code_prefix ?? "", country: r?.country ?? "",
    region: r?.region ?? "", starts_on: r?.starts_on ?? "", ends_on: r?.ends_on ?? "", status: r?.status ?? "active",
    description: r?.description ?? "",
    targets: Object.fromEntries(Object.entries(r?.targets ?? {}).map(([key, n]) => [key, String(n)])),
  });
});

function body(): RoundIn {
  const targets: Partial<Record<NeedKey, number>> = {};
  for (const key of NEED_KEYS) {
    const n = Number(form.targets[key]);
    if (form.targets[key] && Number.isInteger(n) && n >= 0) targets[key] = n;
  }
  return {
    name: form.name.trim(), country: form.country.trim(), region: form.region.trim(),
    starts_on: form.starts_on || null, ends_on: form.ends_on || null, status: form.status, description: form.description.trim(), targets,
    ...(props.round ? {} : { code_prefix: form.code_prefix.trim().toUpperCase() }),
  };
}

async function submit() {
  submitted.value = true;
  if (!valid.value || saving.value) return;
  saving.value = true;
  error.value = "";
  try {
    const saved = props.round ? await assessments.updateRound(props.round.id, body()) : await assessments.createRound(body());
    toast.success(t("assessments.rounds.saved"));
    emit("saved", saved);
  } catch (err) {
    error.value = assessments.resolveError(err);
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <UiModal :open="open" :title="round ? t('assessments.rounds.edit') : t('assessments.rounds.create')" size="lg" @close="emit('close')">
    <form class="space-y-v2-16" novalidate @submit.prevent="submit">
      <div class="grid gap-v2-12 sm:grid-cols-2">
        <UiFormField :label="t('assessments.rounds.name')" required><UiInput v-model="form.name" /></UiFormField>
        <UiFormField :label="t('assessments.rounds.prefix')" :required="!round" :hint="round ? t('assessments.rounds.prefixFixed') : t('assessments.rounds.prefixHint')" :error="prefixError">
          <UiInput v-model="form.code_prefix" class="font-mono uppercase" :disabled="!!round" maxlength="10" autocomplete="off" data-testid="round-prefix" @blur="prefixTouched = true" />
        </UiFormField>
        <UiFormField :label="t('assessments.rounds.status')">
          <UiSelect v-model="form.status" :options="CHOICES.round_status.map((s) => ({ value: s, label: t(`assessments.choices.round_status.${s}`) }))" />
        </UiFormField>
        <UiFormField :label="t('assessments.fields.country')"><UiInput v-model="form.country" /></UiFormField>
        <UiFormField :label="t('assessments.fields.region')"><UiInput v-model="form.region" /></UiFormField>
        <UiFormField :label="t('assessments.rounds.startsOn')"><UiInput v-model="form.starts_on" type="date" /></UiFormField>
        <UiFormField :label="t('assessments.rounds.endsOn')" :error="datesOk ? undefined : t('errors.error.assessments.invalid_dates')"><UiInput v-model="form.ends_on" type="date" /></UiFormField>
        <UiFormField :label="t('assessments.rounds.description')" class="sm:col-span-2"><UiTextarea v-model="form.description" :rows="2" /></UiFormField>
      </div>
      <UiSection :title="t('assessments.rounds.targets')" :description="t('assessments.rounds.targetsHint')" :level="3">
        <div class="grid gap-v2-12 sm:grid-cols-2">
          <UiFormField v-for="key in NEED_KEYS" :key="key" :label="t(`assessments.needs.keys.${key}.title`)">
            <UiNumberInput :model-value="form.targets[key] || null" :decimals="0" :pad-decimals="false" class="max-w-[10rem]" @update:model-value="form.targets[key] = $event ?? ''" />
          </UiFormField>
        </div>
      </UiSection>
      <p v-if="error" class="rounded-v2-md bg-danger-surface px-v2-12 py-v2-8 text-sm text-danger" role="alert">{{ error }}</p>
    </form>
    <template #footer>
      <UiButton variant="outline" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
      <UiButton :loading="saving" :disabled="!valid" data-testid="round-save" @click="submit">{{ t("common.save") }}</UiButton>
    </template>
  </UiModal>
</template>
