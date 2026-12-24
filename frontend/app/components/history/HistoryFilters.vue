<script setup lang="ts">
import type { SelectOption } from "~/components/ui/Select.vue";
import type { HistoryFilterValues } from "~/types/history";
import { HISTORY_ACTIONS, HISTORY_MODULES, HISTORY_SOURCES } from "~/utils/history";

// Filters of the history page. Every change emits the whole value once, so the page
// can write all filters to the URL in a single navigation.
const props = defineProps<{
  modelValue: HistoryFilterValues;
  /** `history.view_all`: the "only mine" switch and the person filter. */
  seesAll: boolean;
  people: SelectOption[];
}>();

const emit = defineEmits<{ "update:modelValue": [value: HistoryFilterValues] }>();

const { t } = useI18n();

function set<K extends keyof HistoryFilterValues>(key: K, value: HistoryFilterValues[K]) {
  emit("update:modelValue", { ...props.modelValue, [key]: value });
}

const options = (keys: readonly string[], prefix: string): SelectOption[] =>
  keys.map((key) => ({ value: key, label: t(`${prefix}.${key}`) }));
const moduleOptions = computed(() => options(HISTORY_MODULES, "history.modules"));
const sourceOptions = computed(() => options(HISTORY_SOURCES, "history.sources"));
const actionOptions = computed(() => options(HISTORY_ACTIONS, "history.actions"));
const showPeople = computed(() => props.seesAll && !props.modelValue.mine);
</script>

<template>
  <div class="mb-4 space-y-3" data-testid="history-filters">
    <div
      v-if="modelValue.request_id"
      class="flex flex-col items-start gap-2 rounded-xl border border-sky-200 bg-sky-50 px-3 py-2 text-sm text-sky-900 sm:flex-row sm:items-center"
      data-testid="history-request-filter"
    >
      <span class="min-w-0 sm:flex-1">{{ t("history.filters.oneRequest") }}</span>
      <UiButton variant="outline" size="sm" data-testid="history-request-clear" @click="set('request_id', '')">
        {{ t("history.filters.allRequests") }}
      </UiButton>
    </div>
    <div class="flex flex-wrap items-center gap-x-4 gap-y-3">
      <HistorySearchBox :model-value="modelValue.q" @update:model-value="set('q', $event)" />
      <label v-if="seesAll" class="flex items-center gap-2 text-sm text-slate-700">
        <input
          type="checkbox"
          class="size-4"
          :checked="modelValue.mine"
          data-testid="history-mine"
          @change="set('mine', ($event.target as HTMLInputElement).checked)"
        />
        {{ t("history.filters.mine") }}
      </label>
    </div>
    <div class="grid grid-cols-[repeat(auto-fill,minmax(min(11rem,100%),1fr))] gap-3">
      <UiSelect
        :model-value="modelValue.module"
        :options="moduleOptions"
        :placeholder="t('history.filters.allModules')"
        :aria-label="t('history.filters.module')"
        data-testid="history-filter-module"
        @update:model-value="set('module', $event)"
      />
      <UiSelect
        :model-value="modelValue.source"
        :options="sourceOptions"
        :placeholder="t('history.filters.allSources')"
        :aria-label="t('history.filters.source')"
        data-testid="history-filter-source"
        @update:model-value="set('source', $event)"
      />
      <UiSelect
        :model-value="modelValue.action"
        :options="actionOptions"
        :placeholder="t('history.filters.allActions')"
        :aria-label="t('history.filters.action')"
        data-testid="history-filter-action"
        @update:model-value="set('action', $event)"
      />
      <UiSelect
        v-if="showPeople"
        :model-value="modelValue.actor"
        :options="people"
        :placeholder="t('history.filters.everyone')"
        :aria-label="t('history.filters.person')"
        data-testid="history-filter-person"
        @update:model-value="set('actor', $event)"
      />
      <label class="flex items-center gap-2 text-sm text-slate-600">
        <span class="shrink-0">{{ t("history.filters.from") }}</span>
        <UiInput
          type="date"
          :model-value="modelValue.from"
          :max="modelValue.to || undefined"
          data-testid="history-filter-from"
          @update:model-value="set('from', $event)"
        />
      </label>
      <label class="flex items-center gap-2 text-sm text-slate-600">
        <span class="shrink-0">{{ t("history.filters.to") }}</span>
        <UiInput
          type="date"
          :model-value="modelValue.to"
          :min="modelValue.from || undefined"
          data-testid="history-filter-to"
          @update:model-value="set('to', $event)"
        />
      </label>
    </div>
  </div>
</template>
