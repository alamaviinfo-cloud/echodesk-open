<script setup lang="ts">
import { computed, ref, watch } from "vue";
import type { GoalArea, GoalStatus, OrphanGoal } from "~/types/orphanWorkflow";
import type { PersonRef } from "~/types/orphans";
import { useOrphanMonitoring } from "~/composables/useOrphanMonitoring";
import { choiceOptions } from "~/utils/orphans";
import { GOAL_AREAS, GOAL_STATUSES, goalBody, type GoalDraft, goalDraft } from "~/utils/orphanGoals";

// One goal of the needs plan: for this child or the whole household, who and until when, a referral to someone outside
// the organization and the outcome.
const props = defineProps<{ open: boolean; orphanId: string; goal: OrphanGoal | null; staff: PersonRef[] }>();
const emit = defineEmits<{ saved: [goal: OrphanGoal]; close: [] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const monitoring = useOrphanMonitoring();
const draft = ref<GoalDraft>(goalDraft(null));
const tried = ref(false);
const busy = ref(false);

watch(() => [props.open, props.goal?.id], () => {
  draft.value = goalDraft(props.goal);
  tried.value = false;
});

const missingGoal = computed(() => !draft.value.goal.trim());

async function save() {
  if (busy.value) return;
  tried.value = true;
  if (missingGoal.value) return;
  busy.value = true;
  try {
    const answer = props.goal
      ? await monitoring.updateGoal(props.orphanId, props.goal.id, goalBody(draft.value, false))
      : await monitoring.addGoal(props.orphanId, goalBody(draft.value, true));
    toast.success(t("orphans.goals.saved"));
    emit("saved", answer);
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <UiModal :open="open" size="md" :title="t(goal ? 'orphans.goals.editTitle' : 'orphans.goals.newTitle')" @close="emit('close')">
    <form class="space-y-v2-12" data-testid="orphan-goal-form" @submit.prevent="save">
      <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2">
        <UiFormField :label="t('orphans.goals.fields.area')" required>
          <UiSelect :model-value="draft.area" :options="choiceOptions(t, 'orphans.goals.areas', GOAL_AREAS)" data-testid="goal-area" @update:model-value="draft.area = $event as GoalArea" />
        </UiFormField>
        <UiFormField :label="t('orphans.goals.fields.status')">
          <UiSelect :model-value="draft.status" :options="choiceOptions(t, 'orphans.goals.statuses', GOAL_STATUSES)" @update:model-value="draft.status = $event as GoalStatus" />
        </UiFormField>
      </div>
      <UiFormField :label="t('orphans.goals.fields.goal')" :error="tried && missingGoal ? t('errors.error.orphans.goal_required') : undefined" required>
        <UiTextarea v-model="draft.goal" :rows="2" maxlength="500" data-testid="goal-text" />
      </UiFormField>
      <fieldset v-if="!goal" class="m-0 flex flex-wrap gap-v2-16 border-0 p-0">
        <legend class="mb-v2-4 text-v2-body-sm font-medium">{{ t("orphans.goals.fields.for_child") }}</legend>
        <label class="flex min-h-10 items-center gap-v2-8"><input v-model="draft.for_child" type="radio" :value="true" class="size-4" /> {{ t("orphans.goals.forChild") }}</label>
        <label class="flex min-h-10 items-center gap-v2-8"><input v-model="draft.for_child" type="radio" :value="false" class="size-4" data-testid="goal-household" /> {{ t("orphans.goals.forHousehold") }}</label>
      </fieldset>
      <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2">
        <UiFormField :label="t('orphans.goals.fields.responsible')">
          <UiSelect v-model="draft.responsible_id" :placeholder="t('orphans.form.choose')" :options="staff.map((p) => ({ value: p.id, label: p.name }))" />
        </UiFormField>
        <UiFormField :label="t('orphans.goals.fields.due_on')">
          <UiInput v-model="draft.due_on" type="date" />
        </UiFormField>
      </div>
      <UiFormField :label="t('orphans.goals.fields.referral_note')">
        <UiInput v-model="draft.referral_note" maxlength="300" data-testid="goal-referral" />
      </UiFormField>
      <UiFormField :label="t('orphans.goals.fields.outcome')">
        <UiTextarea v-model="draft.outcome" :rows="2" maxlength="1000" />
      </UiFormField>
    </form>
    <template #footer>
      <UiButton variant="outline" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
      <UiButton :loading="busy" data-testid="goal-save" @click="save">{{ t("common.save") }}</UiButton>
    </template>
  </UiModal>
</template>
