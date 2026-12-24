<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { Search, SlidersHorizontal, X } from "lucide-vue-next";
import UiActionSheet from "~/components/ui/ActionSheet.vue";
import UiButton from "~/components/ui/Button.vue";
import UiFilterBarControls from "~/components/ui/FilterBarControls.vue";
import UiFilterChipPanel from "~/components/ui/FilterChipPanel.vue";
import { useMediaQuery } from "~/composables/useMediaQuery";
import { activeFilterCount, filterDefKeys, valueList, withValue, withoutKeys, type FilterDef, type FilterModel, type FilterValue } from "~/utils/filterBar";
import { mediaBelow } from "~/utils/breakpoints";
import { useCamUi } from "~/composables/useCamUi";

/**
 * Search + a small set of filters above a list, reported as one model object.
 * Wide screens show the filters as one line of chips; the `filters` slot (a page's own fields) opens from a dashed
 * "More" chip, counting the `moreKeys` it fills, which Clear also empties.
 * Below `md` the filters fold into a sheet behind one "Filter (n)" button. Keep the model in the URL with
 * `useQueryFilters`.
 */
const props = withDefaults(defineProps<{
  modelValue: FilterModel;
  filters?: FilterDef[];
  search?: boolean;
  searchKey?: string;
  searchPlaceholder?: string;
  debounce?: number;
  /** The model keys the `filters` slot writes: counted on "More" and in "Filter (n)", emptied by Clear. */
  moreKeys?: string[];
}>(), { filters: () => [], search: true, searchKey: "q", searchPlaceholder: undefined, debounce: 300, moreKeys: () => [] });

const emit = defineEmits<{ "update:modelValue": [model: FilterModel] }>();
const slots = defineSlots<{ filters?: (scope: { model: FilterModel; set: typeof set }) => unknown; end?: () => unknown }>();

const { t } = useI18n();
const phone = useMediaQuery(mediaBelow("md"));
const sheetOpen = ref(false);
/** How many of the slot's fields are filled (each `custom` pair counts). */
const moreCount = computed(() => props.moreKeys.reduce((n, key) => n + valueList(props.modelValue[key]).length, 0));
const active = computed(() => activeFilterCount(props.filters, props.modelValue) + moreCount.value);
const hasFilters = computed(() => props.filters.length > 0 || !!slots.filters);
const ownedKeys = computed(() => [props.searchKey, ...props.filters.flatMap(filterDefKeys), ...props.moreKeys]);
const anySet = computed(() => ownedKeys.value.some((key) => props.modelValue[key] !== undefined));

function set(key: string, value: FilterValue | undefined) {
  const next = withValue(props.modelValue, key, value);
  // A no-op (the same search after trimming) must not emit: a write drops the page number.
  if (JSON.stringify(next[key]) === JSON.stringify(props.modelValue[key])) return;
  emit("update:modelValue", next);
}

function clear() {
  clearTimeout(timer);
  text.value = "";
  sent = "";
  emit("update:modelValue", withoutKeys(props.modelValue, ownedKeys.value));
}

// The box keeps what is typed; the model gets it after the debounce.
const text = ref(String(props.modelValue[props.searchKey] ?? ""));
let timer: ReturnType<typeof setTimeout> | undefined;
/** The search this bar last sent: the model catching up with it (a slow route) is not an outside change. */
let sent = text.value;
watch(() => props.modelValue[props.searchKey], (value) => {
  const incoming = String(value ?? "");
  if (incoming === sent) return;
  // Changed from outside (clear filters, browser back): drop a pending search, show the model's.
  clearTimeout(timer);
  sent = incoming;
  text.value = incoming;
});
function onInput(event: Event) {
  text.value = (event.target as HTMLInputElement).value;
  clearTimeout(timer);
  timer = setTimeout(() => {
    sent = text.value.trim();
    set(props.searchKey, sent);
  }, props.debounce);
}
onBeforeUnmount(() => clearTimeout(timer));
// The search box is a glass field.
const cam = useCamUi();
</script>

<template>
  <div class="flex flex-wrap items-center gap-v2-8" data-testid="filter-bar">
    <!-- On a phone the search takes its own row, so a long hint ("Ad, e-posta, telefon veya kodla ara") is not cut beside Filtrele. -->
    <label v-if="search" class="relative min-w-0 flex-1" :class="phone ? 'basis-full' : 'basis-56'" data-testid="filter-search-label">
      <span class="sr-only">{{ searchPlaceholder ?? t("common.search") }}</span>
      <Search class="pointer-events-none absolute start-v2-12 top-1/2 size-4 -translate-y-1/2 text-v2-muted" aria-hidden="true" />
      <input
        type="search"
        :value="text"
        :placeholder="searchPlaceholder ?? t('common.search')"
        :class="cam ? 'cam-input cam-input--search w-full pe-v2-12 ps-v2-32' : 'h-10 w-full rounded-v2-md border border-v2-border-strong bg-v2-surface pe-v2-12 ps-v2-32 text-base text-v2-text placeholder:text-v2-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring sm:text-v2-body'"
        data-testid="filter-search"
        @input="onInput"
      >
    </label>
    <template v-if="hasFilters && !phone">
      <UiFilterBarControls :filters="filters" :model="modelValue" @set="set">
        <UiFilterChipPanel v-if="slots.filters" id="more" more :label="t('ui.filterBar.more')" :count="moreCount">
          <slot name="filters" :model="modelValue" :set="set" />
        </UiFilterChipPanel>
        <UiButton v-if="anySet" variant="ghost" size="sm" data-testid="filter-clear" @click="clear">
          <X class="size-4" aria-hidden="true" />
          {{ t("ui.filterBar.clear") }}
        </UiButton>
      </UiFilterBarControls>
    </template>
    <UiButton
      v-if="hasFilters && phone"
      variant="outline"
      aria-haspopup="dialog"
      :aria-expanded="sheetOpen"
      data-testid="filter-open"
      @click="sheetOpen = true"
    >
      <SlidersHorizontal class="size-4" aria-hidden="true" />
      {{ active ? t("ui.filterBar.filterCount", { n: active }) : t("ui.filterBar.filter") }}
    </UiButton>
    <UiButton v-if="anySet && !phone && !hasFilters" variant="ghost" size="sm" data-testid="filter-clear" @click="clear">
      <X class="size-4" aria-hidden="true" />
      {{ t("ui.filterBar.clear") }}
    </UiButton>
    <div v-if="slots.end && !phone" class="ms-auto"><slot name="end" /></div>
    <UiActionSheet v-if="hasFilters && phone" :open="sheetOpen" :title="t('ui.filterBar.title')" @close="sheetOpen = false">
      <div class="space-y-v2-16 pb-v2-8">
        <UiFilterBarControls :filters="filters" :model="modelValue" stacked @set="set" />
        <slot name="filters" :model="modelValue" :set="set" />
        <div class="flex gap-v2-8">
          <UiButton variant="outline" class="flex-1" :disabled="!anySet" data-testid="filter-sheet-clear" @click="clear">{{ t("ui.filterBar.clear") }}</UiButton>
          <UiButton class="flex-1" data-testid="filter-sheet-done" @click="sheetOpen = false">{{ t("ui.filterBar.show") }}</UiButton>
        </div>
      </div>
    </UiActionSheet>
  </div>
</template>
