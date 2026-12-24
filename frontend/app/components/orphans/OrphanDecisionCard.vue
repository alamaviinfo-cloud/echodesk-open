<script setup lang="ts">
import { computed, ref, useId } from "vue";
import { AlertTriangle, ChevronDown } from "lucide-vue-next";
import type { OrphanDecision } from "~/types/orphanWorkflow";
import { DECISION_WARNINGS, decisionTarget, outcomeFamily } from "~/utils/orphanWorkflow";
import OrphanDecisionActions from "~/components/orphans/OrphanDecisionActions.vue";
import { useMediaQuery } from "~/composables/useMediaQuery";
import { mediaBelow } from "~/utils/breakpoints";

// One decision of the queue (or the file's open one): what is asked, from whom, since when, what to check, and the
// four-eyes buttons. `showFile` adds the file link and the score button (the queue). A settled decision the
// queue keeps folds to one line (file, kind, outcome); it is never undone, so there is no "Undo".
// `phoneFold` (the file page's open decision): below `md` the card starts closed at its header plus days waiting and
// the number of things to check, so the file's tabs stay on the first screen; "Details" opens the rest. Same fields.
const props = defineProps<{ decision: OrphanDecision; showFile?: boolean; phoneFold?: boolean }>();
const emit = defineEmits<{ changed: [decision: OrphanDecision]; score: [orphanId: string] }>();

const { t } = useI18n();
const fmt = useFormat();
const KNOWN: readonly string[] = DECISION_WARNINGS;
const target = computed(() => decisionTarget(props.decision));
const days = computed(() => Math.max(0, Math.floor((Date.now() - new Date(props.decision.prepared_at).getTime()) / 86_400_000)));
const folded = computed(() => props.decision.outcome !== "pending");
const warning = (code: string) => (KNOWN.includes(code) ? t(`orphans.decisions.warnings.${code}`) : code);
const phone = useMediaQuery(mediaBelow("md"));
const foldable = computed(() => !!props.phoneFold && phone.value);
const expanded = ref(false);
const open = computed(() => !foldable.value || expanded.value);
const bodyId = `decision-body-${useId()}`;
</script>

<template>
  <article v-if="folded" class="flex flex-wrap items-center justify-between gap-v2-8 border-b border-v2-border py-v2-12" :data-decision="decision.id" data-testid="decision-folded">
    <p class="min-w-0 text-v2-body-sm">
      <span class="font-mono">{{ decision.file_number }}</span> · {{ t(`orphans.decisions.kinds.${decision.kind}`) }}
    </p>
    <UiStatusBadge :family="outcomeFamily(decision.outcome)" :label="t(`orphans.decisions.outcomes.${decision.outcome}`)" />
  </article>
  <article v-else class="space-y-v2-12 rounded-v2-lg border border-v2-border bg-v2-surface p-v2-16" :data-decision="decision.id" data-testid="decision-card">
    <div class="flex flex-wrap items-start justify-between gap-v2-8">
      <div class="min-w-0">
        <p class="font-semibold">
          <NuxtLink v-if="showFile" :to="`/orphans/${decision.orphan_id}`" class="font-mono hover:underline">{{ decision.file_number }}</NuxtLink>
          <span v-else class="font-mono">{{ decision.file_number }}</span>
          · {{ t(`orphans.decisions.kinds.${decision.kind}`) }}
        </p>
        <p class="text-v2-body-sm text-v2-muted">
          {{ t(`orphans.statuses.${decision.from_status}`) }}<template v-if="target"> → {{ t(`orphans.statuses.${target}`) }}</template>
          <template v-if="decision.reason"> · {{ t(`orphans.reasons.${decision.reason}`) }}</template>
        </p>
      </div>
      <UiStatusBadge :family="outcomeFamily(decision.outcome)" :label="t(`orphans.decisions.outcomes.${decision.outcome}`)" />
    </div>
    <div v-if="foldable" class="flex flex-wrap items-center justify-between gap-v2-8" data-testid="decision-fold">
      <p v-if="!expanded" class="text-v2-body-sm text-v2-muted">
        {{ t("orphans.decisions.daysWaiting", { n: days }, days) }}
        <template v-if="decision.warnings.length"> · <span class="text-v2-waiting">{{ t("orphans.decisions.fold.warnings", { n: decision.warnings.length }) }}</span></template>
      </p>
      <UiButton size="sm" variant="ghost" class="ms-auto" :aria-expanded="expanded" :aria-controls="bodyId" data-testid="decision-fold-toggle" @click="expanded = !expanded">
        {{ expanded ? t("orphans.decisions.fold.hide") : t("orphans.decisions.fold.show") }}
        <ChevronDown class="size-4 transition-transform duration-150" :class="expanded && 'rotate-180'" aria-hidden="true" />
      </UiButton>
    </div>
    <div v-show="open" :id="bodyId" class="space-y-v2-12" data-testid="decision-body">
      <p v-if="decision.note" class="whitespace-pre-line text-v2-body-sm"><span class="text-v2-muted">{{ t("orphans.decisions.proposalNote") }}:</span> {{ decision.note }}</p>
      <div v-if="decision.warnings.length" class="space-y-v2-4" data-testid="decision-warnings">
        <p class="text-v2-body-sm font-medium">{{ t("orphans.decisions.warningsTitle") }}</p>
        <ul class="flex flex-wrap gap-v2-8">
          <li v-for="code in decision.warnings" :key="code" class="flex items-center gap-v2-4 rounded-v2-sm border border-v2-waiting-border bg-v2-waiting-surface px-v2-8 py-v2-4 text-v2-body-sm text-v2-waiting">
            <AlertTriangle class="size-4 shrink-0" aria-hidden="true" /> {{ warning(code) }}
          </li>
        </ul>
      </div>
      <p class="text-v2-body-sm text-v2-muted">
        {{ t("orphans.decisions.preparedBy", { name: decision.prepared_by?.name ?? "", date: fmt.date(decision.prepared_at) }) }}
        <template v-if="decision.outcome === 'pending'"> · {{ t("orphans.decisions.daysWaiting", { n: days }, days) }}</template>
      </p>
      <p v-if="decision.decide_by" class="text-v2-body-sm text-v2-muted">{{ t("orphans.decisions.decideBy", { date: fmt.date(decision.decide_by) }) }}</p>
      <div class="flex flex-wrap items-start justify-between gap-v2-8">
        <OrphanDecisionActions :decision="decision" @changed="emit('changed', $event)" />
        <UiButton v-if="showFile" size="sm" variant="outline" data-testid="decision-score" @click="emit('score', decision.orphan_id)">{{ t("orphans.decisions.showScore") }}</UiButton>
      </div>
    </div>
  </article>
</template>
