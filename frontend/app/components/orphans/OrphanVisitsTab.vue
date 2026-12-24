<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { MapPin, Plus } from "lucide-vue-next";
import type { OrphanTask, OrphanVisit, OrphanWellbeing, WellbeingArea } from "~/types/orphanWorkflow";
import type { OrphanDetail } from "~/types/orphans";
import { useOrphanMonitoring } from "~/composables/useOrphanMonitoring";
import { visitFamily, wellbeingShown } from "~/utils/orphanVisits";
import OrphanTaskList from "~/components/orphans/OrphanTaskList.vue";

// Ziyaretler: the next visit, the visits made or not made (with their coded reason), the wellbeing forms (never part
// of the score) and the file's open tasks. New visits are entered on the phone form, offline if need be.
const props = defineProps<{ orphan: OrphanDetail }>();
const emit = defineEmits<{ changed: [] }>();

const { t } = useI18n();
const api = useApi();
const fmt = useFormat();
const router = useRouter();
const charity = useCharity();
const monitoring = useOrphanMonitoring();
const visits = ref<OrphanVisit[]>([]);
const wellbeing = ref<OrphanWellbeing[]>([]);
const tasks = ref<OrphanTask[]>([]);
const state = ref<"loading" | "ready" | "error">("loading");
const error = ref("");

const canClose = computed(() => props.orphan.can.edit || props.orphan.can.decide);
// The file's editors (edit, or edit_assigned on their own file) record visits; the server checks the same.
const canAdd = computed(() => props.orphan.can.edit);
const openTasks = computed(() => tasks.value.filter((task) => task.status === "open"));
// The wellbeing protection score is a trace of a sealed record: protection officers only (wellbeingShown).
const forms = computed(() => {
  const officer = charity.hasPermission("orphans.protection");
  return wellbeing.value.map((row) => ({ row, ...wellbeingShown(row, officer) }));
});

async function load() {
  try {
    [visits.value, wellbeing.value, tasks.value] = await Promise.all([
      monitoring.visits(props.orphan.id), monitoring.wellbeing(props.orphan.id), monitoring.fileTasks(props.orphan.id),
    ]);
    state.value = "ready";
  } catch (err) {
    error.value = api.resolveError(err);
    state.value = "error";
  }
}
watch(() => props.orphan.id, load, { immediate: true });

const yesNo = (value: boolean | null) => (value === null ? "" : t(value ? "orphans.visits.yes" : "orphans.visits.no"));
function findings(visit: OrphanVisit): string {
  const parts = [
    visit.child_seen === null ? "" : `${t("orphans.visits.fields.child_seen")} ${yesNo(visit.child_seen)}`,
    visit.school_attendance ? `${t("orphans.visits.fields.school")}: ${t(`orphans.visits.school.${visit.school_attendance}`)}` : "",
    visit.health_status ? `${t("orphans.visits.fields.health")}: ${t(`orphans.visits.health.${visit.health_status}`)}` : "",
    visit.support_received ? `${t("orphans.visits.fields.support")} ${t(`orphans.visits.support.${visit.support_received}`)}` : "",
  ];
  return parts.filter(Boolean).join(" · ");
}
const urgent = (areas: WellbeingArea[]) => areas.map((area) => t(`orphans.wellbeing.areas.${area}`)).join(", ");

function closed() {
  void load();
  emit("changed");
}
</script>

<template>
  <div class="space-y-v2-24" data-testid="orphan-visits-tab">
    <UiSkeletonList v-if="state === 'loading'" :rows="3" />
    <UiErrorState v-else-if="state === 'error'" :message="error" @retry="load" />
    <template v-else>
      <UiSection :title="t('orphans.visits.visitsTitle')" :description="orphan.next_visit_date ? t('orphans.visits.nextVisitOn', { date: fmt.date(orphan.next_visit_date) }) : undefined">
        <template v-if="canAdd" #action>
          <UiButton size="sm" @click="router.push(`/orphans/visits/collect?orphan=${orphan.id}`)" data-testid="visit-add"><Plus class="size-4" aria-hidden="true" /> {{ t("orphans.visits.add") }}</UiButton>
        </template>
        <p v-if="!visits.length" class="text-v2-body-sm text-v2-muted">{{ t("orphans.visits.empty") }}</p>
        <ul v-else class="divide-y divide-v2-border rounded-v2-md border border-v2-border bg-v2-surface" data-testid="visit-list">
          <li v-for="visit in visits" :key="visit.id" class="space-y-v2-4 px-v2-12 py-v2-8">
            <div class="flex flex-wrap items-center gap-v2-8">
              <p class="min-w-0 flex-1 font-medium">{{ fmt.date(visit.visit_date) }} · {{ t(`orphans.visits.kinds.${visit.kind}`) }}</p>
              <UiStatusBadge
                :family="visitFamily(visit)"
                :label="visit.outcome === 'done' ? t('orphans.visits.outcomes.done') : t('orphans.visits.notMade', { reason: t(`orphans.visits.reasons.${visit.not_possible_reason || 'other'}`) })"
              />
            </div>
            <p v-if="findings(visit)" class="text-v2-body-sm">{{ findings(visit) }}</p>
            <p v-if="visit.new_needs" class="text-v2-body-sm"><span class="text-v2-muted">{{ t("orphans.visits.fields.new_needs") }}:</span> {{ visit.new_needs }}</p>
            <p v-if="visit.note" class="whitespace-pre-line text-v2-body-sm text-v2-muted">{{ visit.note }}</p>
            <p class="flex flex-wrap items-center gap-v2-8 text-v2-caption text-v2-muted">
              <span v-if="visit.visited_by">{{ t("orphans.visits.by", { name: visit.visited_by.name }) }}</span>
              <span v-if="visit.latitude !== null" class="flex items-center gap-v2-4"><MapPin class="size-4" aria-hidden="true" /> {{ t("orphans.visits.withLocation") }}</span>
              <span v-if="visit.assessment_id">{{ t("orphans.visits.linkedAssessment") }}</span>
            </p>
          </li>
        </ul>
      </UiSection>
      <UiSection :title="t('orphans.tasks.title')">
        <OrphanTaskList :tasks="openTasks" :can-close="canClose" @closed="closed" />
      </UiSection>
      <UiSection v-if="wellbeing.length" :title="t('orphans.visits.wellbeingTitle')" :description="t('orphans.wellbeing.scoreNote')">
        <ul class="divide-y divide-v2-border rounded-v2-md border border-v2-border bg-v2-surface" data-testid="wellbeing-list">
          <li v-for="form in forms" :key="form.row.id" class="space-y-v2-4 px-v2-12 py-v2-8" :data-wellbeing="form.row.id">
            <p class="font-medium">{{ fmt.date(form.row.assessed_on) }}</p>
            <p class="text-v2-body-sm tabular-nums">
              <template v-for="(score, i) in form.areas" :key="score.area">{{ i ? " · " : "" }}{{ t(`orphans.wellbeing.areas.${score.area}`) }} {{ score.value }}</template>
            </p>
            <p v-if="form.urgent.length" class="text-v2-body-sm text-danger">{{ t("orphans.wellbeing.urgent", { areas: urgent(form.urgent) }) }}</p>
          </li>
        </ul>
      </UiSection>
    </template>
  </div>
</template>
