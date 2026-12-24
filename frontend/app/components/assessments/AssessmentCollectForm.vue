<script setup lang="ts">
import { useCamStickyBar } from "~/composables/useCamStickyBar";
import { computed, nextTick, reactive, ref } from "vue";
import { ChevronLeft, ChevronRight, Send } from "lucide-vue-next";
import type { AssessmentField, AssessmentRound } from "~/types/assessments";
import { useHouseholdMembers } from "~/composables/useHouseholdMembers";
import { SECTIONS } from "~/utils/assessments/choices";
import { errorSection, validateForm, type AssessmentFormState, type FormErrors, type FormValue } from "~/utils/assessments/form";
import AssessmentGpsButton from "~/components/assessments/AssessmentGpsButton.vue";
import AssessmentHouseholdPicker from "~/components/assessments/AssessmentHouseholdPicker.vue";
import AssessmentRosterEditor from "~/components/assessments/AssessmentRosterEditor.vue";
import AssessmentSectionFields from "~/components/assessments/AssessmentSectionFields.vue";
import AssessmentSignatureInput from "~/components/assessments/AssessmentSignatureInput.vue";

/**
 * The phone form: the office form's questions one section per page, progress on top, Back / Next / Send in the
 * thumb zone. The first page picks the round (cached for offline use) and the household (a registry one only
 * while online); the last offers "Use my location" and the signature. Its words follow the app language (Arabic RTL).
 */
const props = defineProps<{ initial: AssessmentFormState; rounds: AssessmentRound[]; online: boolean; submitting: boolean; serverError: string }>();
const emit = defineEmits<{ submit: [state: AssessmentFormState]; dirty: [value: boolean] }>();
const { t } = useI18n();
// An opaque bar that stops above the phone tab bar.
const stickyBar = useCamStickyBar();
const charity = useCharity();
const clone = (value: AssessmentFormState): AssessmentFormState => JSON.parse(JSON.stringify(value));
const state = reactive<AssessmentFormState>(clone(props.initial));
const start = JSON.stringify(props.initial);
const errors = ref<FormErrors>({});
const thisYear = new Date().getFullYear();
const STEPS = ["setup", ...SECTIONS.map((s) => s.key), "finish"];
const index = ref(0);
const top = ref<HTMLElement | null>(null);
const step = computed(() => STEPS[index.value]!);
const section = computed(() => SECTIONS.find((s) => s.key === step.value) ?? null);
const canSearch = computed(() => props.online && charity.hasPermission("beneficiaries.view"));
const registry = useHouseholdMembers(computed(() => (props.online && state.household.mode === "existing" ? state.household.id : null)));
const percent = computed(() => Math.round(((index.value + 1) / STEPS.length) * 100));

const markDirty = () => emit("dirty", JSON.stringify(state) !== start);
const setField = (key: AssessmentField, value: FormValue) => {
  state.data[key] = value;
  markDirty();
};

async function go(to: number) {
  index.value = Math.max(0, Math.min(STEPS.length - 1, to));
  markDirty();
  await nextTick();
  top.value?.scrollIntoView({ block: "start" });
  top.value?.focus();
}

function stepErrors(): FormErrors {
  errors.value = validateForm(state, thisYear);
  return Object.fromEntries(Object.entries(errors.value).filter(([key]) => errorSection(key) === step.value));
}

function next() {
  if (Object.keys(stepErrors()).length) return;
  void go(index.value + 1);
}

function send() {
  errors.value = validateForm(state, thisYear);
  const first = Object.keys(errors.value)[0];
  if (first) return void go(STEPS.indexOf(errorSection(first)));
  emit("submit", clone(state));
}
</script>

<template>
  <div class="space-y-v2-16" data-testid="assessment-collect-form">
    <div ref="top" tabindex="-1" class="space-y-v2-8 outline-none">
      <p class="flex justify-between text-sm text-v2-muted">
        <span class="font-medium text-v2-text">{{ t(step === "setup" || step === "finish" ? `assessments.collect.steps.${step}` : `assessments.sections.${step}.title`) }}</span>
        <span class="tabular-nums">{{ t("assessments.collect.stepOf", { n: index + 1, total: STEPS.length }) }}</span>
      </p>
      <div class="h-1.5 overflow-hidden rounded-full bg-v2-subtle" role="progressbar" :aria-valuenow="percent" aria-valuemin="0" aria-valuemax="100" :aria-label="t('assessments.collect.progress')">
        <div class="h-full rounded-full bg-v2-brand transition-transform duration-200" :style="{ width: `${percent}%` }" />
      </div>
    </div>

    <div class="rounded-v2-lg border border-v2-border bg-v2-surface p-v2-16">
      <div v-if="step === 'setup'" class="space-y-v2-16">
        <UiFormField :label="t('assessments.form.round')" required :error="errors.round ? t(errors.round) : undefined">
          <div class="flex flex-col gap-v2-8">
            <label v-for="round in rounds" :key="round.id" class="flex min-h-12 cursor-pointer items-center gap-v2-12 rounded-v2-md border border-v2-border px-v2-12 has-[:checked]:border-v2-brand has-[:checked]:bg-v2-brand-soft">
              <input v-model="state.round_id" type="radio" name="collect-round" :value="round.id" :aria-label="`${round.code_prefix} ${round.name}`" class="size-4 accent-primary-600" @change="markDirty">
              <span class="font-mono text-sm">{{ round.code_prefix }}</span>
              <span class="min-w-0 flex-1 truncate text-sm">{{ round.name }}</span>
            </label>
          </div>
        </UiFormField>
        <AssessmentHouseholdPicker v-model="state.household" :can-search="canSearch" :locked="!!state.based_on_id" :error="errors.household ? t(errors.household) : undefined" @update:model-value="markDirty" />
        <p v-if="!online" class="text-sm text-v2-muted">{{ t("assessments.collect.offlineHousehold") }}</p>
      </div>
      <AssessmentRosterEditor v-else-if="step === 'members'" v-model="state.members" :existing="registry.members.value" :errors="errors" :this-year="thisYear" @update:model-value="markDirty" />
      <AssessmentSectionFields v-else-if="section" :section="section" :data="state.data" :errors="errors" @set="setField" />
      <div v-else class="space-y-v2-16">
        <UiFormField :label="t('assessments.collect.gpsLabel')" :hint="t('assessments.collect.gpsHint')">
          <AssessmentGpsButton v-model="state.gps" />
        </UiFormField>
        <UiFormField :label="t('assessments.collect.signatureLabel')" :hint="t('assessments.collect.signatureHint')">
          <AssessmentSignatureInput v-model="state.signature" />
        </UiFormField>
        <p class="text-sm text-v2-muted">{{ t("assessments.collect.finishHint") }}</p>
      </div>
      <p v-if="serverError" class="mt-v2-12 rounded-v2-md bg-danger-surface px-v2-12 py-v2-8 text-sm text-danger" role="alert">{{ serverError }}</p>
    </div>

    <div :class="stickyBar" class="sticky bottom-0 z-10 -mx-v2-16 flex gap-v2-8 border-t border-v2-border bg-v2-surface px-v2-16 py-v2-12 pb-safe-3">
      <UiButton v-if="index > 0" variant="outline" class="h-12 flex-1" data-testid="collect-prev" @click="go(index - 1)">
        <ChevronLeft class="size-5 rtl:-scale-x-100" aria-hidden="true" /> {{ t("assessments.collect.prev") }}
      </UiButton>
      <UiButton v-if="step !== 'finish'" class="h-12 flex-1" data-testid="collect-next" @click="next">
        {{ t("assessments.collect.next") }} <ChevronRight class="size-5 rtl:-scale-x-100" aria-hidden="true" />
      </UiButton>
      <UiButton v-else class="h-12 flex-1" :loading="submitting" data-testid="collect-send" @click="send">
        <Send class="size-5 rtl:-scale-x-100" aria-hidden="true" /> {{ t("assessments.collect.send") }}
      </UiButton>
    </div>
  </div>
</template>
