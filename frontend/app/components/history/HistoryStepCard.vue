<script setup lang="ts">
import { Undo2 } from "lucide-vue-next";
import type { ChangeEntry, HistoryStep } from "~/types/history";

// One request's changes (a save, an AI action, an import) as one card.
// Several changes share a header with who/when and "undo all of it".
const props = defineProps<{ step: HistoryStep; showRoot?: boolean; busyKey: string | null }>();

const emit = defineEmits<{ revert: [entry: ChangeEntry]; revertStep: [step: HistoryStep] }>();

const LIMIT = 5;
const { t } = useI18n();
const expanded = ref(false);

const grouped = computed(() => props.step.entries.length > 1);
const first = computed(() => props.step.entries[0]!);
const count = computed(() => props.step.entries.length);
const visible = computed(() => (expanded.value ? props.step.entries : props.step.entries.slice(0, LIMIT)));
</script>

<template>
  <UiCard class="p-4" data-testid="history-step">
    <div v-if="grouped" class="mb-3 flex flex-wrap items-start justify-between gap-2 border-b border-border pb-3">
      <div class="min-w-0 space-y-0.5">
        <HistoryEntryMeta :entry="first" />
        <p class="text-xs text-slate-600">{{ t("history.stepCount", { n: count }, count) }}</p>
      </div>
      <UiButton
        v-if="step.revertable.length > 1"
        variant="outline"
        size="sm"
        :loading="busyKey === step.requestId"
        :disabled="!!busyKey"
        data-testid="history-undo-all"
        @click="emit('revertStep', step)"
      >
        <Undo2 v-if="busyKey !== step.requestId" class="size-4" aria-hidden="true" /> {{ t("history.undoAll") }}
      </UiButton>
    </div>
    <ul :class="grouped && 'divide-y divide-border'">
      <li v-for="entry in visible" :key="entry.id" :class="grouped && 'py-3 first:pt-0 last:pb-0'">
        <HistoryEntryRow
          :entry="entry"
          :compact="grouped"
          :show-root="showRoot"
          :busy="busyKey === entry.id"
          :disabled="!!busyKey"
          @revert="emit('revert', $event)"
        />
      </li>
    </ul>
    <button
      v-if="count > LIMIT"
      type="button"
      class="mt-3 rounded text-sm font-medium text-primary-700 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      :aria-expanded="expanded"
      data-testid="history-step-toggle"
      @click="expanded = !expanded"
    >
      {{ expanded ? t("history.showLess") : t("history.showAllChanges", { n: count }, count) }}
    </button>
  </UiCard>
</template>
