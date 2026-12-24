<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { Scale } from "lucide-vue-next";
import type { OrphanDecision } from "~/types/orphanWorkflow";
import { useOrphanDecisions } from "~/composables/useOrphanDecisions";
import { usePageRefresh } from "~/composables/usePageRefresh";
import OrphanDecisionCard from "~/components/orphans/OrphanDecisionCard.vue";
import OrphanScorePanel from "~/components/orphans/OrphanScorePanel.vue";

// Decision queue (`orphans.program`): every open decision, oldest first, with what to check and the score's
// explanation one tap away. Deciding needs `orphans.decide` and someone other than the preparer.
definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const api = useApi();
const charity = useCharity();
const decisions = useOrphanDecisions();
usePageTitle(computed(() => t("orphans.decisions.title")));

const charityId = computed(() => charity.current.value?.id ?? "");
const rows = ref<OrphanDecision[]>([]);
const state = ref<"loading" | "ready" | "error">("loading");
const error = ref("");
const scoreFor = ref<string | null>(null);

let seq = 0;
async function load() {
  if (!charityId.value) return;
  const at = ++seq;
  try {
    const answer = await decisions.list({ outcome: "pending" });
    if (at !== seq) return;
    rows.value = answer;
    state.value = "ready";
  } catch (err) {
    if (at !== seq) return;
    error.value = api.resolveError(err);
    state.value = "error";
  }
}
// Tenant: a switch drops the previous charity's queue and closes the score
// panel in the same tick and voids the read still out; the queue is keyed by the charity, so a decider's form open on
// a card goes with it (before, a form left open could be sent to the new charity's address).
watch(charityId, (id, before) => {
  if (!before || id === before) return;
  seq++;
  [rows.value, state.value, error.value, scoreFor.value] = [[], "loading", "", null];
}, { flush: "sync" });
watch(charityId, load, { immediate: true });
onBeforeUnmount(() => seq++);
usePageRefresh(load);

/** A settled decision stays in the queue, folded to its outcome line, until the next read. */
function changed(answer: OrphanDecision) {
  rows.value = rows.value.map((d) => (d.id === answer.id ? answer : d));
}
</script>

<template>
  <div class="space-y-v2-16">
    <PageHeader :title="t('orphans.decisions.title')" :description="t('orphans.decisions.subtitle')" :icon="Scale" back-to="/orphans" :back-label="t('orphans.title')" />
    <UiSkeletonList v-if="state === 'loading'" variant="cards" :rows="3" />
    <UiErrorState v-else-if="state === 'error'" :message="error || t('orphans.decisions.loadFailed')" @retry="load" />
    <EmptyState v-else-if="!rows.length" :icon="Scale" :title="t('orphans.decisions.empty')" :description="t('orphans.decisions.emptyHint')" data-testid="decisions-empty" />
    <div v-else :key="charityId" class="space-y-v2-12" data-testid="decision-queue">
      <OrphanDecisionCard v-for="decision in rows" :key="decision.id" :decision="decision" show-file @changed="changed" @score="scoreFor = $event" />
    </div>
    <UiDrawer :open="!!scoreFor" :title="t('orphans.score.title')" @close="scoreFor = null">
      <OrphanScorePanel v-if="scoreFor" :orphan-id="scoreFor" expanded />
    </UiDrawer>
  </div>
</template>
