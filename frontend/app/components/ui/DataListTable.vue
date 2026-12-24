<script setup lang="ts" generic="Row">
import { computed, ref } from "vue";
import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-vue-next";
import type { RouteLocationRaw } from "vue-router";
import UiDataListOpen from "~/components/ui/DataListOpen.vue";
import { useCamFlip } from "~/composables/useCamFlip";
import { arrowStepFor } from "~/utils/recordPanel";
import { alignClass, ariaSort, cellValue, displayValue, hideBelowClass, primaryColumn, rowKeyOf, tableColumns, type DataListColumn, type DataListSort, type RowKey, type RowKeyOf } from "~/utils/dataList";

/** `UiDataList` from `md` up: a real table (caption, column headers, `aria-sort`). */
const props = defineProps<{
  rows: Row[];
  columns: DataListColumn<Row>[];
  rowKey: RowKeyOf<Row>;
  label: string;
  rowTo?: (row: Row) => RouteLocationRaw | undefined;
  clickable?: boolean;
  selectable?: boolean;
  selected: readonly RowKey[];
  /** Key of the row open in the record panel (`UiDataList` `panel`); rows get `data-row-key` when set. */
  currentKey?: string | null;
  sort?: DataListSort | null;
}>();
const emit = defineEmits<{ open: [row: Row]; toggle: [key: RowKey]; toggleAll: []; sort: [key: string] }>();
const slots = defineSlots<Record<string, (scope: { row: Row; value?: unknown }) => unknown>>();

const { t } = useI18n();
const shown = computed(() => tableColumns(props.columns));
const primary = computed(() => primaryColumn(props.columns));
const keys = computed(() => props.rows.map((row) => rowKeyOf(row, props.rowKey)));
// Rows slide to their new places when the rows change (filter, sort).
const body = ref<HTMLElement | null>(null);
useCamFlip(() => body.value);
const allOn = computed(() => keys.value.length > 0 && keys.value.every((key) => props.selected.includes(key)));
const someOn = computed(() => keys.value.some((key) => props.selected.includes(key)));
const display = displayValue;
const primaryName = (row: Row) => (primary.value ? display(cellValue(row, primary.value)) : "");

// A list that opens a record panel: ↑/↓ on a row's link moves to the next row's link;
// Enter opens it. While the panel is open it holds the focus, and its own ↑/↓ step through the same rows.
function moveRow(event: KeyboardEvent) {
  if (props.currentKey === undefined) return;
  const direction = arrowStepFor(event);
  const from = (event.target as Element | null)?.closest?.("[data-testid='data-list-open']");
  if (!direction || !from) return;
  const links = Array.from(body.value?.querySelectorAll<HTMLElement>("[data-testid='data-list-open']") ?? []);
  const next = links[links.indexOf(from as HTMLElement) + direction];
  if (!next) return;
  event.preventDefault();
  next.focus();
}
</script>

<template>
  <div class="overflow-x-auto" data-testid="data-list-table">
    <table class="w-full border-collapse text-v2-body text-v2-text">
      <caption class="sr-only">{{ label }}</caption>
      <thead class="text-v2-body-sm text-v2-muted">
        <tr class="border-b border-v2-border-strong">
          <th v-if="selectable" scope="col" class="w-10 ps-v2-16">
            <input
              type="checkbox"
              class="size-4 accent-v2-brand"
              :checked="allOn"
              :indeterminate="someOn && !allOn"
              :aria-label="t('ui.dataList.selectAll')"
              data-testid="data-list-select-all"
              @change="emit('toggleAll')"
            >
          </th>
          <th
            v-for="column in shown"
            :key="column.key"
            scope="col"
            :aria-sort="column.sortable ? ariaSort(sort, column.key) : undefined"
            class="px-v2-12 pb-v2-12 pt-v2-4 font-medium"
            :class="[alignClass(column), column === primary ? '' : hideBelowClass(column)]"
          >
            <button
              v-if="column.sortable"
              type="button"
              class="inline-flex items-center gap-v2-4 rounded-v2-sm transition-colors duration-150 hover:text-v2-strong focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              :data-testid="`data-list-sort-${column.key}`"
              @click="emit('sort', column.key)"
            >
              {{ column.label }}
              <ArrowUp v-if="sort?.key === column.key && sort.dir === 'asc'" class="size-3.5" aria-hidden="true" />
              <ArrowDown v-else-if="sort?.key === column.key" class="size-3.5" aria-hidden="true" />
              <ArrowUpDown v-else class="size-3.5 opacity-60" aria-hidden="true" />
            </button>
            <template v-else>{{ column.label }}</template>
          </th>
          <th v-if="slots.actions" scope="col" class="w-12"><span class="sr-only">{{ t("common.actions") }}</span></th>
        </tr>
      </thead>
      <tbody ref="body" @keydown="moveRow">
        <tr
          v-for="(row, index) in rows"
          :key="keys[index]"
          class="border-b border-v2-border transition-colors duration-150 hover:bg-v2-subtle"
          data-testid="data-list-row"
          :data-echo-id="String(keys[index])"
          :data-row-key="currentKey !== undefined ? String(keys[index]) : undefined"
          :data-panel-current="currentKey !== undefined ? String(keys[index]) === currentKey : undefined"
          :aria-current="currentKey !== undefined && String(keys[index]) === currentKey ? 'true' : undefined"
        >
          <td v-if="selectable" class="ps-v2-16">
            <input
              type="checkbox"
              class="size-4 accent-v2-brand"
              :checked="selected.includes(keys[index]!)"
              :aria-label="t('ui.dataList.selectRow', { name: primaryName(row) })"
              @change="emit('toggle', keys[index]!)"
            >
          </td>
          <td v-for="column in shown" :key="column.key" class="px-v2-12 py-3.5" :class="[alignClass(column), column === primary ? '' : hideBelowClass(column), column.class]">
            <UiDataListOpen v-if="column === primary" :to="rowTo?.(row)" :clickable="clickable" @open="emit('open', row)">
              <slot :name="`cell-${column.key}`" :row="row" :value="cellValue(row, column)">{{ display(cellValue(row, column)) }}</slot>
            </UiDataListOpen>
            <slot v-else :name="`cell-${column.key}`" :row="row" :value="cellValue(row, column)">{{ display(cellValue(row, column)) }}</slot>
          </td>
          <td v-if="slots.actions" class="pe-v2-8 text-end"><slot name="actions" :row="row" /></td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
