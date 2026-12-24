<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { Map as MapIcon } from "lucide-vue-next";
import type { AssessmentRound, NeedKey, NeedsSummary } from "~/types/assessments";
import { useAssessmentsApi } from "~/composables/useAssessmentsApi";
import AssessmentNeedCard from "~/components/assessments/AssessmentNeedCard.vue";
import AssessmentNeedDrawer from "~/components/assessments/AssessmentNeedDrawer.vue";
import AssessmentNeedTable from "~/components/assessments/AssessmentNeedTable.vue";

/**
 * The needs map: the six questions of the form as ready filters over every household's newest assessment, for one
 * round or all; counts by region and community (numbers only), and the list behind a count.
 */
const props = defineProps<{ rounds: AssessmentRound[] }>();
const { t } = useI18n();
const fmt = useFormat();
const charity = useCharity();
const assessments = useAssessmentsApi();
const roundId = useRouteTab<string>("round", "");
const summary = ref<NeedsSummary | null>(null);
const state = ref<"loading" | "ready" | "error">("loading");
const error = ref("");
const openKey = ref<NeedKey | null>(null);
let seq = 0;

const roundOptions = computed(() => props.rounds.map((r) => ({ value: r.id, label: `${r.code_prefix} · ${r.name}` })));

async function load() {
  if (!charity.current.value?.id) return;
  const id = ++seq;
  if (!summary.value) state.value = "loading";
  try {
    const result = await assessments.needs(roundId.value || null);
    if (id !== seq) return;
    summary.value = result;
    state.value = "ready";
  } catch (err) {
    if (id !== seq) return;
    error.value = assessments.resolveError(err);
    state.value = "error";
  }
}
watch([roundId, () => charity.current.value?.id], load, { immediate: true });
</script>

<template>
  <div class="space-y-v2-24" data-testid="needs-map">
    <div class="flex flex-wrap items-end gap-v2-12">
      <UiFormField :label="t('assessments.needs.round')" class="min-w-[14rem]">
        <UiSelect v-model="roundId" :options="roundOptions" :placeholder="t('assessments.needs.allRounds')" />
      </UiFormField>
      <p v-if="summary" class="pb-v2-8 text-sm tabular-nums text-v2-muted">
        {{ t("assessments.needs.assessed", { n: fmt.number(summary.assessed_households) }, summary.assessed_households) }}
      </p>
    </div>
    <UiSkeletonList v-if="state === 'loading'" variant="cards" :rows="6" />
    <UiErrorState v-else-if="state === 'error'" :message="error" @retry="load" />
    <EmptyState v-else-if="summary && !summary.assessed_households" :icon="MapIcon" :title="t('assessments.needs.empty')" :description="t('assessments.needs.emptyHint')" />
    <template v-else-if="summary">
      <ul class="grid grid-cols-[repeat(auto-fill,minmax(min(18rem,100%),1fr))] items-start gap-v2-12">
        <AssessmentNeedCard v-for="card in summary.filters" :key="card.key" :card="card" @open="openKey = card.key" />
      </ul>
      <AssessmentNeedTable :filters="summary.filters" by="by_region" />
      <AssessmentNeedTable :filters="summary.filters" by="by_community" />
    </template>
    <AssessmentNeedDrawer
      :open="!!openKey"
      :need-key="openKey"
      :round-id="roundId || null"
      @close="openKey = null"
    />
  </div>
</template>
