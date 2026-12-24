<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { ClipboardList, Plus } from "lucide-vue-next";
import type { Supervision, SupervisionFileRow } from "~/types/orphanWorkflow";
import { useOrphanMonitoring } from "~/composables/useOrphanMonitoring";
import { usePageRefresh } from "~/composables/usePageRefresh";
import { addDaysIso, todayIso } from "~/utils/date";
import OrphanSupervisionList from "~/components/orphans/OrphanSupervisionList.vue";
import OrphanTaskList from "~/components/orphans/OrphanTaskList.vue";

// Ziyaretler — the supervisor's screen (`orphans.program`): due and overdue visits, files without a recent update,
// intake visits not made, open work, decisions waiting, expiring documents, goals and reassessments due, then the
// next 30 days' visit plan.
// "Only my files" narrows everything to the files I am responsible for.
definePageMeta({ middleware: "auth" });

const PLAN_DAYS = 30;
const FILE_LISTS = [
  { key: "visits_overdue", detail: "visit" },
  { key: "visits_due", detail: "visit" },
  { key: "stale_files", detail: "update" },
  { key: "intake_visit_missing", detail: "none" },
  { key: "documents_expiring", detail: "document" },
  { key: "reassessment_due", detail: "assessment" },
] as const;

const { t } = useI18n();
const api = useApi();
const fmt = useFormat();
const router = useRouter();
const charity = useCharity();
const monitoring = useOrphanMonitoring();
usePageTitle(computed(() => t("orphans.visits.title")));

const charityId = computed(() => charity.current.value?.id ?? "");
const mine = ref(false);
const data = ref<Supervision | null>(null);
const plan = ref<SupervisionFileRow[]>([]);
const state = ref<"loading" | "ready" | "error">("loading");
const error = ref("");
const canCollect = computed(() => charity.hasPermission("orphans.edit") || charity.hasPermission("orphans.edit_assigned"));
const canClose = computed(() => canCollect.value || charity.hasPermission("orphans.decide"));
const empty = computed(() => !!data.value && Object.values(data.value.counts).every((n) => !n));

let seq = 0;
async function load() {
  if (!charityId.value) return;
  const at = ++seq;
  try {
    const today = todayIso();
    const [supervision, rows] = await Promise.all([
      monitoring.supervision(mine.value),
      monitoring.visitPlan(today, addDaysIso(today, PLAN_DAYS), mine.value),
    ]);
    if (at !== seq) return;
    data.value = supervision;
    plan.value = rows;
    state.value = "ready";
  } catch (err) {
    if (at !== seq) return;
    error.value = api.resolveError(err);
    state.value = "error";
  }
}
// Tenant: a switch drops the previous charity's lists in the same tick
// (the task lists and their close form unmount with them) and voids reads still out; the newest read wins.
watch(charityId, (id, before) => {
  if (!before || id === before) return;
  seq++;
  [data.value, plan.value, state.value, error.value] = [null, [], "loading", ""];
}, { flush: "sync" });
watch([charityId, mine], load, { immediate: true });
onBeforeUnmount(() => seq++);
// The counts sit in the section titles (overdue first), no number tiles; a task closes in its row.
usePageRefresh(load);
</script>

<template>
  <div class="space-y-v2-24">
    <PageHeader :title="t('orphans.visits.title')" :description="t('orphans.visits.subtitle')" :icon="ClipboardList" back-to="/orphans" :back-label="t('orphans.title')">
      <template v-if="canCollect" #actions>
        <UiButton data-testid="visit-collect" @click="router.push('/orphans/visits/collect')"><Plus class="size-4" aria-hidden="true" /> {{ t("orphans.visits.collect.start") }}</UiButton>
      </template>
    </PageHeader>
    <label class="flex items-center gap-v2-8">
      <UiSwitch :checked="mine" labelledby="visits-mine" testid="visits-mine" @change="mine = ($event.target as HTMLInputElement).checked" />
      <span id="visits-mine" class="text-v2-body-sm">{{ t("orphans.visits.mine") }}</span>
    </label>
    <UiSkeletonList v-if="state === 'loading'" :rows="4" />
    <UiErrorState v-else-if="state === 'error'" :message="error || t('orphans.visits.loadFailed')" @retry="load" />
    <template v-else-if="data">
      <EmptyState v-if="empty" bare :icon="ClipboardList" :title="t('orphans.visits.allClear')" data-testid="visits-all-clear" />
      <template v-for="list in FILE_LISTS" :key="list.key">
        <UiSection v-if="data[list.key].length" :title="`${t(`orphans.visits.counts.${list.key}`)} · ${fmt.number(data.counts[list.key])}`" :data-testid="`supervision-${list.key}`">
          <OrphanSupervisionList :rows="data[list.key]" :detail="list.detail" />
        </UiSection>
      </template>
      <UiSection v-if="data.suspensions_near_deadline.length" :title="t('orphans.visits.counts.suspensions_near_deadline')" data-testid="supervision-suspensions">
        <OrphanTaskList :tasks="data.suspensions_near_deadline" :can-close="false" show-file />
      </UiSection>
      <UiSection v-if="data.tasks.length" :title="data.counts.tasks_overdue ? `${t('orphans.tasks.title')} · ${fmt.number(data.counts.tasks_open)} · ${t('orphans.cam.overdueCount', { n: data.counts.tasks_overdue })}` : `${t('orphans.tasks.title')} · ${fmt.number(data.counts.tasks_open)}`" data-testid="supervision-tasks">
        <OrphanTaskList :tasks="data.tasks" :can-close="canClose" show-file inline @closed="load" />
      </UiSection>
      <UiSection v-if="data.decisions_waiting.length" :title="`${t('orphans.visits.counts.decisions_waiting')} · ${fmt.number(data.counts.decisions_waiting)}`" data-testid="supervision-decisions">
        <ul class="divide-y divide-v2-border rounded-v2-md border border-v2-border">
          <li v-for="row in data.decisions_waiting" :key="row.decision_id">
            <NuxtLink :to="`/orphans/${row.orphan_id}`" class="flex flex-wrap items-baseline gap-x-v2-8 px-v2-12 py-v2-8 hover:bg-v2-subtle">
              <span class="font-mono text-v2-body-sm">{{ row.file_number }}</span>
              <span class="min-w-0 flex-1">{{ t(`orphans.decisions.kinds.${row.kind}`) }}</span>
              <span class="text-v2-body-sm text-v2-muted">{{ t("orphans.decisions.daysWaiting", { n: row.days_waiting }, row.days_waiting) }}</span>
            </NuxtLink>
          </li>
        </ul>
      </UiSection>
      <UiSection v-if="data.goals_review_due.length" :title="t('orphans.visits.counts.goals_review_due')" data-testid="supervision-goals">
        <ul class="divide-y divide-v2-border rounded-v2-md border border-v2-border">
          <li v-for="goal in data.goals_review_due" :key="goal.id">
            <NuxtLink :to="goal.orphan_id ? `/orphans/${goal.orphan_id}?tab=plan` : '/orphans'" class="flex flex-wrap items-baseline gap-x-v2-8 px-v2-12 py-v2-8 hover:bg-v2-subtle">
              <span v-if="goal.file_number" class="font-mono text-v2-body-sm">{{ goal.file_number }}</span>
              <span class="min-w-0 flex-1 truncate">{{ t(`orphans.goals.areas.${goal.area}`) }} · {{ goal.goal }}</span>
              <span v-if="goal.next_review_on" class="text-v2-body-sm text-v2-muted">{{ t("orphans.goals.nextReview", { date: fmt.date(goal.next_review_on) }) }}</span>
            </NuxtLink>
          </li>
        </ul>
      </UiSection>
      <UiSection :title="t('orphans.visits.planTitle')" :description="t('orphans.visits.planRange', { n: PLAN_DAYS })" data-testid="visit-plan">
        <OrphanSupervisionList v-if="plan.length" :rows="plan" detail="visit" />
        <p v-else class="text-v2-body-sm text-v2-muted">{{ t("orphans.visits.planEmpty") }}</p>
      </UiSection>
    </template>
  </div>
</template>
