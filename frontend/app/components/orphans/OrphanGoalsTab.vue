<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { Pencil, Plus } from "lucide-vue-next";
import type { OrphanGoal } from "~/types/orphanWorkflow";
import type { OrphanDetail, PersonRef } from "~/types/orphans";
import { useOrphanMonitoring } from "~/composables/useOrphanMonitoring";
import { useOrphans } from "~/composables/useOrphans";
import { goalFamily, goalOpen, reviewDue } from "~/utils/orphanGoals";
import { todayIso } from "~/utils/date";
import OrphanGoalModal from "~/components/orphans/OrphanGoalModal.vue";

// The needs plan: the household's goals and this child's, reviewed every three months ("Reviewed" sets the next
// review). Another child's goals stay on that child's file.
const props = defineProps<{ orphan: OrphanDetail }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const fmt = useFormat();
const charity = useCharity();
const monitoring = useOrphanMonitoring();
const orphans = useOrphans();
const goals = ref<OrphanGoal[]>([]);
const state = ref<"loading" | "ready" | "error">("loading");
const error = ref("");
const editing = ref<OrphanGoal | null>(null);
const adding = ref(false);
const staff = ref<PersonRef[]>([]);
const today = todayIso();
const canEdit = computed(() => props.orphan.can.edit);

async function load() {
  try {
    goals.value = await monitoring.goals(props.orphan.id);
    state.value = "ready";
  } catch (err) {
    error.value = api.resolveError(err);
    state.value = "error";
  }
}
watch(() => props.orphan.id, load, { immediate: true });

/** The people to choose from load once, when the form first opens (they need `members.view`). */
let staffAsked = false;
async function loadStaff() {
  if (staffAsked) return;
  staffAsked = true;
  staff.value = charity.hasPermission("members.view") ? await orphans.staff().catch(() => []) : [];
}

function open(goal: OrphanGoal | null) {
  void loadStaff();
  editing.value = goal;
  adding.value = true;
}

function saved(goal: OrphanGoal) {
  adding.value = false;
  goals.value = goals.value.some((g) => g.id === goal.id) ? goals.value.map((g) => (g.id === goal.id ? goal : g)) : [...goals.value, goal];
}

async function review(goal: OrphanGoal) {
  try {
    saved(await monitoring.updateGoal(props.orphan.id, goal.id, { reviewed: true }));
    toast.success(t("orphans.goals.reviewed"));
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}

const whom = (goal: OrphanGoal) =>
  goal.orphan_id === null ? t("orphans.goals.forHousehold") : goal.orphan_id === props.orphan.id ? t("orphans.goals.forChild") : t("orphans.goals.forOther", { file: goal.file_number ?? "" });
</script>

<template>
  <UiSection :title="t('orphans.goals.title')" :description="t('orphans.goals.subtitle')" data-testid="orphan-goals-tab">
    <template v-if="canEdit" #action>
      <UiButton size="sm" data-testid="goal-add" @click="open(null)"><Plus class="size-4" aria-hidden="true" /> {{ t("orphans.goals.add") }}</UiButton>
    </template>
    <UiSkeletonList v-if="state === 'loading'" :rows="2" />
    <UiErrorState v-else-if="state === 'error'" compact :message="error || t('orphans.goals.loadFailed')" @retry="load" />
    <EmptyState v-else-if="!goals.length" bare :title="t('orphans.goals.empty')" :description="t('orphans.goals.emptyHint')" />
    <ul v-else class="divide-y divide-v2-border rounded-v2-md border border-v2-border bg-v2-surface" data-testid="goal-list">
      <li v-for="goal in goals" :key="goal.id" class="space-y-v2-4 px-v2-12 py-v2-12" :data-goal="goal.id">
        <div class="flex flex-wrap items-center gap-v2-8">
          <p class="min-w-0 flex-1 font-medium">{{ t(`orphans.goals.areas.${goal.area}`) }} · {{ goal.goal }}</p>
          <UiStatusBadge :family="goalFamily(goal.status)" :label="t(`orphans.goals.statuses.${goal.status}`)" />
        </div>
        <p class="text-v2-body-sm text-v2-muted">
          {{ whom(goal) }}
          <template v-if="goal.responsible"> · {{ goal.responsible.name }}</template>
          <template v-if="goal.due_on"> · {{ t("orphans.tasks.due", { date: fmt.date(goal.due_on) }) }}</template>
        </p>
        <p v-if="goal.referral_note" class="text-v2-body-sm"><span class="text-v2-muted">{{ t("orphans.goals.fields.referral_note") }}:</span> {{ goal.referral_note }}</p>
        <p v-if="goal.outcome" class="text-v2-body-sm"><span class="text-v2-muted">{{ t("orphans.goals.fields.outcome") }}:</span> {{ goal.outcome }}</p>
        <div class="flex flex-wrap items-center gap-v2-8">
          <UiStatusBadge v-if="reviewDue(goal, today)" family="waiting" :label="t('orphans.goals.reviewDue')" />
          <span v-else-if="goal.next_review_on" class="text-v2-caption text-v2-muted">{{ t("orphans.goals.nextReview", { date: fmt.date(goal.next_review_on) }) }}</span>
          <template v-if="canEdit">
            <UiButton v-if="goalOpen(goal)" size="sm" variant="ghost" data-testid="goal-review" @click="review(goal)">{{ t("orphans.goals.review") }}</UiButton>
            <UiButton size="sm" variant="ghost" data-testid="goal-edit" @click="open(goal)"><Pencil class="size-4" aria-hidden="true" /> {{ t("orphans.goals.edit") }}</UiButton>
          </template>
        </div>
      </li>
    </ul>
    <OrphanGoalModal v-if="canEdit" :open="adding" :orphan-id="orphan.id" :goal="editing" :staff="staff" @saved="saved" @close="adding = false" />
  </UiSection>
</template>
