<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { Gauge, Info } from "lucide-vue-next";
import type { OrphanScore, OrphanScoreSummary } from "~/types/orphanWorkflow";
import { useOrphanDecisions } from "~/composables/useOrphanDecisions";
import OrphanScoreCriteria from "~/components/orphans/OrphanScoreCriteria.vue";

// The priority score and its explanation. It only suggests an order for the waiting list: the panel says so every
// time, and nothing on the page accepts or rejects by it. The wellbeing form is never part of it.
const props = defineProps<{ orphanId: string; summary?: OrphanScoreSummary | null; expanded?: boolean }>();

const { t } = useI18n();
const api = useApi();
const fmt = useFormat();
const decisions = useOrphanDecisions();
const score = ref<OrphanScore | null>(null);
const open = ref(!!props.expanded);
const busy = ref(false);
const error = ref("");

const scored = computed(() => score.value?.scored ?? props.summary?.scored ?? null);
const total = computed(() => score.value?.total ?? props.summary?.total ?? null);
const waiting = computed(() => score.value?.waiting_points ?? props.summary?.waiting_points ?? 0);
const used = computed(() => score.value?.explanation?.assessment ?? null);

async function load() {
  busy.value = true;
  error.value = "";
  try {
    score.value = await decisions.score(props.orphanId);
  } catch (err) {
    error.value = api.resolveError(err);
  } finally {
    busy.value = false;
  }
}

watch(() => props.orphanId, () => {
  score.value = null;
  if (open.value || props.summary === undefined) void load();
}, { immediate: true });

function toggle() {
  open.value = !open.value;
  if (open.value && !score.value) void load();
}
</script>

<template>
  <UiSection :title="t('orphans.score.title')" data-testid="orphan-score">
    <template v-if="scored" #action>
      <UiButton size="sm" variant="outline" :aria-expanded="open" data-testid="score-toggle" @click="toggle">{{ t(open ? "orphans.score.hide" : "orphans.score.show") }}</UiButton>
    </template>
    <div class="space-y-v2-12">
      <UiSkeleton v-if="scored === null && busy" class="h-10 w-40" />
      <UiErrorState v-else-if="scored === null && error" compact :message="error" @retry="load" />
      <p v-else-if="scored === false" class="text-v2-body-sm text-v2-muted" data-testid="score-missing">{{ t("orphans.score.notScored") }}</p>
      <div v-else-if="scored" class="flex flex-wrap items-baseline gap-x-v2-16 gap-y-v2-4">
        <p class="flex items-center gap-v2-8 text-v2-title font-semibold tabular-nums" data-testid="score-total">
          <Gauge class="size-5 text-v2-muted" aria-hidden="true" /> {{ t("orphans.score.points", { n: fmt.number(total ?? 0) }) }}
        </p>
        <p class="text-v2-body-sm text-v2-muted tabular-nums">
          {{ t("orphans.score.base") }} {{ fmt.number(score?.base ?? (total ?? 0) - waiting) }} · {{ t("orphans.score.waiting") }} {{ fmt.number(waiting) }}
        </p>
      </div>
      <template v-if="open && scored">
        <UiSkeletonList v-if="busy && !score" :rows="3" />
        <UiErrorState v-else-if="error" compact :message="error" @retry="load" />
        <template v-else-if="score?.explanation?.criteria">
          <p v-if="used" class="text-v2-body-sm text-v2-muted">{{ t("orphans.score.assessment", { code: used.code, date: used.visit_date ? fmt.date(used.visit_date) : "" }) }}</p>
          <OrphanScoreCriteria :criteria="score?.explanation?.criteria ?? []" />
          <p v-if="score?.explanation?.hidden_points" class="text-v2-body-sm text-v2-muted" data-testid="score-hidden-total">
            {{ t("orphans.score.hidden", { n: fmt.number(score?.explanation?.hidden_points ?? 0) }) }}
          </p>
        </template>
      </template>
      <p class="flex items-start gap-v2-8 text-v2-body-sm text-v2-muted" role="note" data-testid="score-decides-nothing">
        <Info class="mt-0.5 size-4 shrink-0" aria-hidden="true" /> {{ t("orphans.score.decidesNothing") }}
      </p>
    </div>
  </UiSection>
</template>
