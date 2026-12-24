<script setup lang="ts" generic="Row">
import { computed, nextTick, ref, useSlots, watch } from "vue";
import type { RouteLocationRaw } from "vue-router";
import EmptyState from "~/components/EmptyState.vue";
import UiCardGrid from "~/components/ui/CardGrid.vue";
import UiDataListCards from "~/components/ui/DataListCards.vue";
import UiDataListTable from "~/components/ui/DataListTable.vue";
import UiErrorState from "~/components/ui/ErrorState.vue";
import UiSkeletonList from "~/components/ui/SkeletonList.vue";
import { useDelayedLoading } from "~/composables/useDelayedLoading";
import { useMediaQuery } from "~/composables/useMediaQuery";
import type { RecordPanel } from "~/composables/useRecordPanel";
import { nextSort, rowKeyOf, toggleAll, toggleKey, type DataListColumn, type DataListSort, type RowKey, type RowKeyOf } from "~/utils/dataList";
import { mediaBelow } from "~/utils/breakpoints";

/**
 * A list of records: one column definition renders a table from `md` up and cards
 * below it, with the loading, empty, filtered-empty and error states built in. It never sorts or filters its rows:
 * sorting is reported through `update:sort`. With a `#card` slot the list can also be a grid of record cards: always
 * with `view="cards"`, and on phones whatever the view.
 */
const props = withDefaults(defineProps<{
  rows: Row[];
  columns: DataListColumn<Row>[];
  rowKey: RowKeyOf<Row>;
  label: string;
  rowTo?: (row: Row) => RouteLocationRaw | undefined;
  clickable?: boolean;
  loading?: boolean;
  error?: string | boolean | null;
  retrying?: boolean;
  filtered?: boolean;
  emptyTitle: string;
  emptyDescription?: string;
  filteredTitle?: string;
  selectable?: boolean;
  selected?: RowKey[];
  sort?: DataListSort | null;
  total?: number;
  skeletonRows?: number;
  /** "cards" shows the `#card` slot in a `UiCardGrid` at every width (needs the slot; no selection there). */
  view?: "table" | "cards";
  /**
   * Opt-in: rows open this record panel (`useRecordPanel`): the primary cell links to
   * `?item=<key>`, the open row is marked, and focus comes back to it when the panel closes. Overrides `rowTo`.
   */
  panel?: RecordPanel;
  /** With `panel`: rows for which this is false keep `rowTo` instead (a row the panel does not show). */
  panelRow?: (row: Row) => boolean;
}>(), { view: "table", rowTo: undefined, panel: undefined, error: null, emptyDescription: undefined, filteredTitle: undefined, selected: () => [], sort: null, total: undefined, skeletonRows: 5 });

const emit = defineEmits<{
  "row-click": [row: Row];
  "update:selected": [keys: RowKey[]];
  "update:sort": [sort: DataListSort | null];
  retry: [];
  "clear-filters": [];
}>();

const { t } = useI18n();
const phone = useMediaQuery(mediaBelow("md"));
const keys = computed(() => props.rows.map((row) => rowKeyOf(row, props.rowKey)));
const hasRows = computed(() => props.rows.length > 0);
// Rows already on screen stay through a reload; a skeleton only shows on a slow load and never blinks.
const skeleton = useDelayedLoading(() => props.loading && !hasRows.value);
const errorMessage = computed(() => (typeof props.error === "string" && props.error ? props.error : undefined));
const capped = computed(() => props.total !== undefined && props.total > props.rows.length);
const slots = useSlots();
const asCards = computed(() => !!slots.card && (props.view === "cards" || phone.value));

const root = ref<HTMLElement | null>(null);
const linkFor = computed(() => {
  const panel = props.panel;
  if (!panel) return props.rowTo;
  return (row: Row) => (props.panelRow && !props.panelRow(row) ? props.rowTo?.(row) : panel.hrefFor(rowKeyOf(row, props.rowKey)));
});
const currentKey = computed(() => props.panel?.id.value || null);
const isCurrent = (key: RowKey | undefined) => currentKey.value !== null && String(key) === currentKey.value;

// The panel stepped through rows: when it closes, focus lands on the row that was open last, not the first one.
let lastOpen: string | null = null;
watch(currentKey, (key, before) => {
  if (key) lastOpen = key;
  else if (before && lastOpen) {
    const target = lastOpen;
    lastOpen = null;
    void nextTick(() => {
      const row = Array.from(root.value?.querySelectorAll<HTMLElement>("[data-row-key]") ?? []).find((el) => el.dataset.rowKey === target);
      row?.querySelector<HTMLElement>("a, button")?.focus({ preventScroll: false });
    });
  }
});
</script>

<template>
  <div ref="root" class="space-y-v2-12" data-testid="data-list" :aria-busy="loading || undefined">
    <UiSkeletonList v-if="skeleton" :variant="asCards ? 'cards' : phone ? 'list' : 'table'" :rows="skeletonRows" />
    <template v-else>
      <UiErrorState v-if="error" :compact="hasRows" :message="errorMessage" :retrying="retrying" @retry="emit('retry')" />
      <EmptyState
        v-if="!hasRows && !error"
        :title="filtered ? (filteredTitle ?? t('common.noMatches')) : emptyTitle"
        :description="filtered ? t('common.noMatchesHint') : emptyDescription"
        :variant="filtered ? 'filtered' : 'default'"
        illustrated
        @clear="emit('clear-filters')"
      >
        <template v-if="!filtered && $slots['empty-actions']" #actions><slot name="empty-actions" /></template>
      </EmptyState>
      <template v-if="hasRows">
        <UiCardGrid v-if="asCards" :label="label">
          <li
            v-for="(row, index) in rows"
            :key="keys[index]"
            :data-echo-id="String(keys[index])"
            :data-row-key="panel ? String(keys[index]) : undefined"
            :data-panel-current="panel ? isCurrent(keys[index]) : undefined"
          >
            <slot name="card" :row="row" :href="panel ? panel.hrefFor(keys[index]!) : undefined" :current="isCurrent(keys[index])" />
          </li>
        </UiCardGrid>
        <component
          v-else
          :is="phone ? UiDataListCards : UiDataListTable"
          :rows="rows"
          :columns="columns"
          :row-key="rowKey"
          :label="label"
          :row-to="linkFor"
          :current-key="panel ? currentKey : undefined"
          :clickable="clickable"
          :selectable="selectable"
          :selected="selected"
          :sort="phone ? undefined : sort"
          @open="(row: Row) => emit('row-click', row)"
          @toggle="(key: RowKey) => emit('update:selected', toggleKey(selected, key))"
          @toggle-all="emit('update:selected', toggleAll(selected, keys))"
          @sort="(key: string) => emit('update:sort', nextSort(sort, key))"
        >
          <template v-for="(_, name) in $slots" #[name]="scope"><slot :name="name" v-bind="scope ?? {}" /></template>
        </component>
        <p v-if="capped" class="text-v2-body-sm text-v2-muted" data-testid="data-list-count">
          {{ t("common.showingOf", { shown: rows.length, total }) }}
        </p>
        <slot name="footer" />
      </template>
    </template>
  </div>
</template>
