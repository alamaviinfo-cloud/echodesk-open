<script setup lang="ts">
import type { HistoryStep } from "~/types/history";
import type { RecordPanel } from "~/composables/useRecordPanel";
import HistoryCamRow from "~/components/history/HistoryCamRow.vue";

// The steps flat on the sheet, one summary line each; the open one is marked current.
defineProps<{ steps: HistoryStep[]; panel: RecordPanel; refreshing: boolean; hasMore: boolean; loadingMore: boolean }>();
const emit = defineEmits<{ more: [] }>();

const { t } = useI18n();
</script>

<template>
  <div>
    <ol class="divide-y divide-v2-border border-y border-v2-border" :aria-busy="refreshing || undefined" data-testid="history-list">
      <li v-for="step in steps" :key="step.key" :data-panel-current="step.key === panel.id.value || undefined">
        <HistoryCamRow :step="step" :href="panel.hrefFor(step.key)" :current="step.key === panel.id.value" />
      </li>
    </ol>
    <div v-if="hasMore" class="mt-v2-16 flex justify-center">
      <UiButton variant="outline" :loading="loadingMore" data-testid="history-load-more" @click="emit('more')">
        {{ t("common.loadMore") }}
      </UiButton>
    </div>
  </div>
</template>
