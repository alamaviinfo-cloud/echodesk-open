<script setup lang="ts">
import { History } from "lucide-vue-next";
import type { PageBack } from "~/utils/pageBack";
import type { SelectOption } from "~/components/ui/Select.vue";
import type { HistoryFilterValues } from "~/types/history";
import type { useChangeHistory } from "~/composables/useChangeHistory";
import { useRecordPanel } from "~/composables/useRecordPanel";
import HistoryCamList from "~/components/history/HistoryCamList.vue";
import HistoryPanel from "~/components/history/HistoryPanel.vue";

/**
 * Glass `/history`: the filters, then one line per step on the sheet; the
 * step's whole field diff and its undo open beside the list (`?item=<step key>`, ↑/↓ through the steps loaded). No
 * primary action: the page is a filter. Same list, same filters, same "only mine" rule as without the glass design.
 */
const props = defineProps<{
  history: ReturnType<typeof useChangeHistory>;
  filters: HistoryFilterValues;
  seesAll: boolean;
  people: SelectOption[];
  filtered: boolean;
  emptyTitle: string;
  emptyHint: string;
  /** The page's back link. */
  back?: PageBack | null;
}>();
const emit = defineEmits<{ "update:filters": [value: HistoryFilterValues]; clear: [] }>();

const { t } = useI18n();
const panel = useRecordPanel({ ids: () => props.history.steps.value.map((step) => step.key) });
</script>

<template>
  <div>
    <PageHeader :title="t('history.title')" :back-to="back?.to" :back-label="back?.label" :description="t('history.subtitle')" />

    <p v-if="!seesAll" class="mb-v2-16 text-v2-body-sm text-v2-muted" data-testid="history-mine-hint">{{ t("history.mineHint") }}</p>

    <HistoryFilters :model-value="filters" :sees-all="seesAll" :people="people" @update:model-value="emit('update:filters', $event)" />

    <UiSkeletonList v-if="history.state.value === 'loading'" variant="list" :rows="6" />
    <UiErrorState v-else-if="history.state.value === 'error'" :message="history.error.value" @retry="history.load()" />
    <EmptyState
      v-else-if="!history.steps.value.length && filtered"
      variant="filtered"
      :title="t('history.cam.emptyFiltered')"
      :description="t('common.noMatchesHint')"
      @clear="emit('clear')"
    />
    <EmptyState v-else-if="!history.steps.value.length" :icon="History" :title="emptyTitle" :description="emptyHint" />
    <HistoryCamList
      v-else
      :steps="history.steps.value"
      :panel="panel"
      :refreshing="history.refreshing.value"
      :has-more="history.hasMore.value"
      :loading-more="history.loadingMore.value"
      @more="history.loadMore()"
    />

    <HistoryPanel :panel="panel" :history="history" />
  </div>
</template>
