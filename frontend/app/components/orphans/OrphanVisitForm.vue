<script setup lang="ts">
import { useCamStickyBar } from "~/composables/useCamStickyBar";
import { computed, reactive, ref } from "vue";
import { Send } from "lucide-vue-next";
import type { VisitFileOption, VisitKind, VisitOutcome } from "~/types/orphanWorkflow";
import { todayIso } from "~/utils/date";
import {
  NOT_POSSIBLE_REASONS, SUPPORT_RECEIVED, VISIT_HEALTH, VISIT_KINDS, VISIT_OUTCOMES, VISIT_SCHOOL, fileLabel, suggestedKind, visitFormErrors,
  visitKeysFor, type VisitFormErrors, type VisitFormState,
} from "~/utils/orphanVisits";
import AssessmentGpsButton from "~/components/assessments/AssessmentGpsButton.vue";
import OrphanChoiceChips from "~/components/orphans/OrphanChoiceChips.vue";
import OrphanWellbeingFields from "~/components/orphans/OrphanWellbeingFields.vue";

// The phone visit form: one page, thumb-sized choices, the send button in the thumb zone. Works offline — it only
// picks from my cached files; the page puts the result in the device queue.
const props = defineProps<{ initial: VisitFormState; files: VisitFileOption[]; submitting: boolean; serverError: string }>();
const emit = defineEmits<{ submit: [state: VisitFormState]; dirty: [value: boolean] }>();

const { t } = useI18n();
// An opaque bar that stops above the phone tab bar.
const stickyBar = useCamStickyBar();
const clone = (value: VisitFormState): VisitFormState => JSON.parse(JSON.stringify(value));
const state = reactive<VisitFormState>(clone(props.initial));
const start = JSON.stringify(props.initial);
const errors = ref<VisitFormErrors>({});
const today = todayIso();

const opts = <Value extends string>(prefix: string, values: readonly Value[]) => values.map((value) => ({ value, label: t(`${prefix}.${value}`) }));
const yesNo = computed(() => [{ value: "yes" as const, label: t("orphans.visits.yes") }, { value: "no" as const, label: t("orphans.visits.no") }]);
const fileOptions = computed(() => props.files.map((file) => ({ value: file.id, label: fileLabel(file) })));
const done = computed(() => state.outcome === "done");
const err = (key: keyof VisitFormErrors) => (errors.value[key] ? t(errors.value[key]!) : undefined);

const touch = () => emit("dirty", JSON.stringify(state) !== start);

function pickChild(id: string) {
  state.orphan_id = id;
  state.kind = suggestedKind(props.files.find((file) => file.id === id)?.status);
  // Another child is another visit: "Edit" keeps the keys only for the same child (a kept key sent for another child
  // is refused for good with client_uuid_conflict when the first send was stored).
  Object.assign(state, visitKeysFor(props.initial, id));
  touch();
}

function send() {
  errors.value = visitFormErrors(state, today);
  if (Object.keys(errors.value).length) return;
  emit("submit", clone(state));
}
</script>

<template>
  <div class="space-y-v2-16" data-testid="visit-form" @input="touch" @click="touch">
    <div class="space-y-v2-16 rounded-v2-lg border border-v2-border bg-v2-surface p-v2-16">
      <UiFormField :label="t('orphans.visits.fields.child')" required :error="err('orphan_id')">
        <UiSelect :model-value="state.orphan_id" :options="fileOptions" :placeholder="t('orphans.visits.collect.pickChild')" data-testid="visit-child" @update:model-value="pickChild" />
      </UiFormField>
      <UiFormField :label="t('orphans.visits.fields.kind')" required>
        <OrphanChoiceChips :model-value="state.kind" :options="opts('orphans.visits.kinds', VISIT_KINDS)" required testid="visit-kind" @update:model-value="state.kind = $event as VisitKind" />
      </UiFormField>
      <p v-if="state.kind === 'reassessment'" class="space-y-v2-4 rounded-v2-md bg-v2-subtle px-v2-12 py-v2-8 text-v2-body-sm" data-testid="visit-reassessment-hint">
        {{ t("orphans.visits.collect.reassessmentHint") }}
        <NuxtLink to="/assessments/collect" class="block font-medium text-v2-brand-text underline">{{ t("orphans.visits.collect.toAssessment") }}</NuxtLink>
      </p>
      <UiFormField :label="t('orphans.visits.fields.date')" required :error="err('visit_date')">
        <UiInput v-model="state.visit_date" type="date" :max="today" data-testid="visit-date" />
      </UiFormField>
      <UiFormField :label="t('orphans.visits.fields.outcome')" required>
        <OrphanChoiceChips :model-value="state.outcome" :options="opts('orphans.visits.outcomes', VISIT_OUTCOMES)" required testid="visit-outcome" @update:model-value="state.outcome = $event as VisitOutcome" />
      </UiFormField>
      <UiFormField v-if="!done" :label="t('orphans.visits.fields.reason')" required :error="err('not_possible_reason')">
        <OrphanChoiceChips v-model="state.not_possible_reason" :options="opts('orphans.visits.reasons', NOT_POSSIBLE_REASONS)" testid="visit-reason" />
      </UiFormField>
      <template v-if="done">
        <UiFormField :label="t('orphans.visits.fields.child_seen')"><OrphanChoiceChips v-model="state.child_seen" :options="yesNo" testid="visit-child-seen" /></UiFormField>
        <UiFormField :label="t('orphans.visits.fields.same_address')"><OrphanChoiceChips v-model="state.same_address" :options="yesNo" /></UiFormField>
        <UiFormField :label="t('orphans.visits.fields.same_caregiver')"><OrphanChoiceChips v-model="state.same_caregiver" :options="yesNo" /></UiFormField>
        <UiFormField :label="t('orphans.visits.fields.school')"><OrphanChoiceChips v-model="state.school_attendance" :options="opts('orphans.visits.school', VISIT_SCHOOL)" /></UiFormField>
        <UiFormField :label="t('orphans.visits.fields.health')" :hint="t('orphans.visits.healthWho')"><OrphanChoiceChips v-model="state.health_status" :options="opts('orphans.visits.health', VISIT_HEALTH)" /></UiFormField>
        <UiFormField :label="t('orphans.visits.fields.support')"><OrphanChoiceChips v-model="state.support_received" :options="opts('orphans.visits.support', SUPPORT_RECEIVED)" /></UiFormField>
        <UiFormField :label="t('orphans.visits.fields.new_needs')" :error="err('new_needs')"><UiTextarea v-model="state.new_needs" :rows="2" /></UiFormField>
      </template>
      <UiFormField :label="t('orphans.visits.fields.note')" :error="err('note')"><UiTextarea v-model="state.note" :rows="3" data-testid="visit-note" /></UiFormField>
      <UiFormField :label="t('orphans.visits.fields.gps')"><AssessmentGpsButton v-model="state.gps" /></UiFormField>
    </div>

    <div v-if="done" class="space-y-v2-16 rounded-v2-lg border border-v2-border bg-v2-surface p-v2-16">
      <label class="flex items-center gap-v2-8">
        <UiSwitch :checked="state.with_wellbeing" labelledby="visit-wellbeing-title" testid="visit-wellbeing" @change="state.with_wellbeing = ($event.target as HTMLInputElement).checked" />
        <span id="visit-wellbeing-title" class="font-medium">{{ t("orphans.wellbeing.toggle") }}</span>
      </label>
      <p v-if="!state.with_wellbeing" class="text-v2-body-sm text-v2-muted">{{ t("orphans.wellbeing.scoreNote") }}</p>
      <OrphanWellbeingFields v-else v-model:scores="state.wellbeing" v-model:note="state.wellbeing_note" :error="err('wellbeing')" />
    </div>

    <p v-if="serverError" class="rounded-v2-md bg-danger-surface px-v2-12 py-v2-8 text-v2-body-sm text-danger" role="alert" data-testid="visit-server-error">{{ serverError }}</p>
    <div :class="stickyBar" class="sticky bottom-0 z-10 -mx-v2-16 border-t border-v2-border bg-v2-surface px-v2-16 py-v2-12 pb-safe-3">
      <UiButton class="h-12 w-full" :loading="submitting" data-testid="visit-send" @click="send">
        <Send class="size-5 rtl:-scale-x-100" aria-hidden="true" /> {{ t("orphans.visits.collect.save") }}
      </UiButton>
    </div>
  </div>
</template>
