<script setup lang="ts">
import { History } from "lucide-vue-next";
import type { ChangeEntry, HistoryStep } from "~/types/history";

// The change history as step cards, with loading / error / empty states and "load more".
withDefaults(
  defineProps<{
    steps: HistoryStep[];
    state: "loading" | "ready" | "error";
    error?: string;
    hasMore: boolean;
    loadingMore?: boolean;
    refreshing?: boolean;
    emptyTitle: string;
    emptyHint?: string;
    showRoot?: boolean;
    busyKey: string | null;
    /** Inside a drawer: compact error, no card around the empty state. */
    compact?: boolean;
  }>(),
  { showRoot: true },
);

const emit = defineEmits<{
  retry: [];
  loadMore: [];
  revert: [entry: ChangeEntry];
  revertStep: [step: HistoryStep];
}>();

const { t } = useI18n();
</script>

<template>
  <UiSkeletonList v-if="state === 'loading'" :rows="5" />
  <UiErrorState v-else-if="state === 'error'" :compact="compact" :message="error" @retry="emit('retry')" />
  <EmptyState v-else-if="!steps.length" :icon="History" :bare="compact" :title="emptyTitle" :description="emptyHint" />
  <div v-else>
    <ol class="space-y-3" :aria-busy="refreshing || undefined" data-testid="history-list">
      <li v-for="step in steps" :key="step.key">
        <HistoryStepCard
          :step="step"
          :show-root="showRoot"
          :busy-key="busyKey"
          @revert="emit('revert', $event)"
          @revert-step="emit('revertStep', $event)"
        />
      </li>
    </ol>
    <div v-if="hasMore" class="mt-4 flex justify-center">
      <UiButton variant="outline" :loading="loadingMore" data-testid="history-load-more" @click="emit('loadMore')">
        {{ t("common.loadMore") }}
      </UiButton>
    </div>
  </div>
</template>
