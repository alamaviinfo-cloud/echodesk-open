<script setup lang="ts" generic="Row">
import { computed, ref } from "vue";
import type { RouteLocationRaw } from "vue-router";
import UiDataListOpen from "~/components/ui/DataListOpen.vue";
import { useCamFlip } from "~/composables/useCamFlip";
import { alignClass, cardColumns, cellValue, displayValue, rowKeyOf, type DataListColumn, type RowKey, type RowKeyOf } from "~/utils/dataList";

/**
 * `UiDataList` below `md`: the same columns as cards (title on its own line, lines under it, label–value pairs).
 * The whole card opens the row; the checkbox and the actions sit above the stretched link.
 */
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
}>();
const emit = defineEmits<{ open: [row: Row]; toggle: [key: RowKey] }>();
const slots = defineSlots<Record<string, (scope: { row: Row; value?: unknown }) => unknown>>();

const { t } = useI18n();
const parts = computed(() => cardColumns(props.columns));
const keys = computed(() => props.rows.map((row) => rowKeyOf(row, props.rowKey)));
// Cards slide to their new places when the rows change (filter, sort).
const list = ref<HTMLElement | null>(null);
useCamFlip(() => list.value);
const title = (row: Row) => (parts.value.primary ? displayValue(cellValue(row, parts.value.primary)) : "");
</script>

<template>
  <ul ref="list" role="list" :aria-label="label" class="divide-y divide-v2-border border-b border-v2-border" data-testid="data-list-cards">
    <li
      v-for="(row, index) in rows"
      :key="keys[index]"
      class="relative py-v2-16 text-v2-body text-v2-text transition-colors duration-150 active:bg-v2-subtle"
      data-testid="data-list-card"
      :data-echo-id="String(keys[index])"
      :data-row-key="currentKey !== undefined ? String(keys[index]) : undefined"
      :data-panel-current="currentKey !== undefined ? String(keys[index]) === currentKey : undefined"
      :aria-current="currentKey !== undefined && String(keys[index]) === currentKey ? 'true' : undefined"
    >
      <div class="flex items-start gap-v2-8">
        <input
          v-if="selectable"
          type="checkbox"
          class="relative z-10 mt-v2-4 size-4 shrink-0 accent-v2-brand"
          :checked="selected.includes(keys[index]!)"
          :aria-label="t('ui.dataList.selectRow', { name: title(row) })"
          @change="emit('toggle', keys[index]!)"
        >
        <p v-if="parts.primary" class="min-w-0 flex-1 break-words">
          <UiDataListOpen :to="rowTo?.(row)" :clickable="clickable" stretched @open="emit('open', row)">
            <slot :name="`cell-${parts.primary.key}`" :row="row" :value="cellValue(row, parts.primary)">{{ title(row) }}</slot>
          </UiDataListOpen>
        </p>
        <div v-if="slots.actions" class="relative z-10 shrink-0"><slot name="actions" :row="row" /></div>
      </div>
      <p v-for="column in parts.secondary" :key="column.key" class="mt-v2-4 break-words text-v2-body-sm text-v2-muted">
        <slot :name="`cell-${column.key}`" :row="row" :value="cellValue(row, column)">{{ displayValue(cellValue(row, column)) }}</slot>
      </p>
      <dl v-if="parts.pairs.length" class="mt-v2-12 grid grid-cols-2 gap-x-v2-12 gap-y-v2-8">
        <div v-for="column in parts.pairs" :key="column.key" class="min-w-0" :class="alignClass(column)">
          <dt class="text-v2-caption text-v2-muted">{{ column.label }}</dt>
          <dd class="break-words" :class="column.numeric ? 'font-v2-strong text-v2-strong' : ''">
            <slot :name="`cell-${column.key}`" :row="row" :value="cellValue(row, column)">{{ displayValue(cellValue(row, column)) }}</slot>
          </dd>
        </div>
      </dl>
    </li>
  </ul>
</template>
