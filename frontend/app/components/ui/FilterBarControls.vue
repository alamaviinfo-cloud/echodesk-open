<script setup lang="ts">
import { computed } from "vue";
import UiInput from "~/components/ui/Input.vue";
import UiSelect from "~/components/ui/Select.vue";
import UiStatusRing from "~/components/ui/StatusRing.vue";
import UiFilterBarSegments from "~/components/ui/FilterBarSegments.vue";
import UiFilterChipMenu from "~/components/ui/FilterChipMenu.vue";
import UiFilterChipPanel from "~/components/ui/FilterChipPanel.vue";
import UiFilterRangeFields from "~/components/ui/FilterRangeFields.vue";
import { useCamUi } from "~/composables/useCamUi";
import { STATUS_FAMILY_STYLE } from "~/utils/status";
import {
  FILTER_CHIP_CLASS, FILTER_CHIP_OFF, FILTER_CHIP_ON, chipGroupAsMenu, chipOn, filterDefId, segmentedChips, toggleChip,
  type FilterDef, type FilterOption, type FilterModel, type FilterValue,
} from "~/utils/filterBar";

type RangeDef = Extract<FilterDef, { type: "range" }>;

/**
 * The declarative filters of `UiFilterBar`. Wide screens (`stacked` off): one line of chips: the first chip group as
 * it is, every box a dropdown chip ("Label ▾", "Label: value" once set), a range one chip with a panel. The phone
 * sheet (`stacked`) keeps the boxes one under the other. Every change is reported as one key and value.
 */
const props = defineProps<{ filters: readonly FilterDef[]; model: FilterModel; stacked?: boolean }>();
const emit = defineEmits<{ set: [key: string, value: FilterValue | undefined] }>();

const { t } = useI18n();
/** A value from the URL that is not among the options is shown as itself, so a counted filter is never blank. */
function optionsWith(options: FilterOption[], value: FilterValue | undefined): FilterOption[] {
  return typeof value === "string" && value && !options.some((o) => o.value === value) ? [...options, { value, label: value }] : options;
}
const text = (value: FilterValue | undefined) => (typeof value === "string" ? value : "");
const asMenu = (def: FilterDef) => !props.stacked && chipGroupAsMenu(props.filters, def);
/** A chip group with its label above it is taller: the row lines its chips up on their bottom edge. */
const anyLabelled = computed(() => props.filters.some((def) => def.type === "chips" && def.labelled));
/**
 * Wide screens, a busy bar (three or more filters besides the status): the first chip group takes its own line and the
 * dropdown chips the line under it. A short bar, and the glass design's compact segmented control, keep them side by side.
 * The default slot ("More", Clear) closes the line of chips.
 */
const ownLine = (def: FilterDef) => !props.stacked && props.filters.length > 3 && props.filters.find((d) => d.type === "chips") === def;

/** "7–12", "7 and over", "12 and under" or nothing: what a range chip says after its label. */
function rangeText(def: RangeDef): string {
  const label = (key: string) => {
    const value = text(props.model[key]);
    return value ? def.options.find((o) => o.value === value)?.label ?? value : "";
  };
  const [min, max] = [label(def.minKey), label(def.maxKey)];
  if (min && max) return `${min}–${max}`;
  if (min) return t("ui.filterBar.atLeast", { n: min });
  return max ? t("ui.filterBar.atMost", { n: max }) : "";
}
// Chips are `cam-chip` (pressed = brand soft), a status chip shows its ring.
const cam = useCamUi();
</script>

<template>
  <div :class="stacked ? 'space-y-v2-16' : ['flex flex-wrap gap-v2-8', anyLabelled ? 'items-end' : 'items-center']" data-testid="filter-controls">
    <template v-for="def in filters" :key="filterDefId(def)">
      <UiFilterChipMenu
        v-if="!stacked && def.type === 'select'"
        :id="def.key"
        :label="def.label"
        :options="def.options"
        :value="model[def.key]"
        :all-label="def.placeholder"
        @set="(value) => emit('set', def.key, value)"
      />
      <UiFilterChipMenu
        v-else-if="def.type === 'chips' && asMenu(def)"
        :id="def.key"
        :label="def.label"
        :options="def.options"
        :value="model[def.key]"
        :multiple="def.multiple"
        @set="(value) => emit('set', def.key, value)"
      />
      <UiFilterChipPanel v-else-if="!stacked && def.type === 'range'" :id="`${def.minKey}-range`" :label="def.label" :value="rangeText(def)">
        <UiFilterRangeFields :def="def" :model="model" @set="(key, value) => emit('set', key, value)" />
      </UiFilterChipPanel>
      <UiFilterRangeFields v-else-if="def.type === 'range'" :def="def" :model="model" @set="(key, value) => emit('set', key, value)" />
      <label v-else-if="def.type === 'select' && def.labelled" class="block space-y-v2-4" :data-testid="`filter-${def.key}-field`">
        <span class="text-v2-body-sm font-v2-strong text-v2-text">{{ def.label }}</span>
        <UiSelect
          :model-value="text(model[def.key])"
          :options="optionsWith(def.options, model[def.key])"
          :placeholder="def.placeholder ?? def.label"
          :aria-label="def.label"
          class="w-full"
          :data-testid="`filter-${def.key}`"
          @update:model-value="(value: string) => emit('set', def.key, value)"
        />
      </label>
      <UiSelect
        v-else-if="def.type === 'select'"
        :model-value="text(model[def.key])"
        :options="optionsWith(def.options, model[def.key])"
        :placeholder="def.placeholder ?? def.label"
        :aria-label="def.label"
        class="w-full"
        :data-testid="`filter-${def.key}`"
        @update:model-value="(value: string) => emit('set', def.key, value)"
      />
      <UiFilterBarSegments
        v-else-if="def.type === 'chips' && cam && !stacked && segmentedChips(def)"
        :def="def"
        :value="model[def.key]"
        @set="(value) => emit('set', def.key, value)"
      />
      <div v-else-if="def.type === 'chips'" role="group" :aria-label="def.label" :class="['flex flex-wrap gap-v2-4', ownLine(def) && 'basis-full']" :data-testid="`filter-${def.key}`">
        <p v-if="stacked || (def.labelled && cam)" class="w-full text-v2-body-sm font-v2-strong text-v2-text">{{ def.label }}</p>
        <button
          v-for="option in def.options"
          :key="option.value"
          type="button"
          :aria-pressed="chipOn(model[def.key], option.value)"
          :class="cam ? 'cam-chip inline-flex items-center' : [FILTER_CHIP_CLASS, chipOn(model[def.key], option.value) ? FILTER_CHIP_ON : FILTER_CHIP_OFF]"
          @click="emit('set', def.key, toggleChip(model[def.key], option.value, !!def.multiple))"
        >
          <template v-if="option.family && cam"><UiStatusRing :family="option.family" /></template>
          <template v-else-if="option.family"><component :is="STATUS_FAMILY_STYLE[option.family].icon" class="size-3.5" aria-hidden="true" /></template>
          {{ option.label }}
        </button>
      </div>
      <fieldset v-else-if="def.type === 'dateRange'" class="flex flex-wrap items-center gap-v2-8" :data-testid="`filter-${def.fromKey}`">
        <legend :class="stacked ? 'mb-v2-4 text-v2-body-sm font-v2-strong text-v2-text' : 'sr-only'">{{ def.label }}</legend>
        <UiInput
          type="date"
          :model-value="text(model[def.fromKey])"
          :aria-label="`${def.label}: ${t('ui.filterBar.from')}`"
          class="w-auto"
          @update:model-value="(value: string) => emit('set', def.fromKey, value)"
        />
        <span class="text-v2-muted" aria-hidden="true">–</span>
        <UiInput
          type="date"
          :model-value="text(model[def.toKey])"
          :aria-label="`${def.label}: ${t('ui.filterBar.to')}`"
          class="w-auto"
          @update:model-value="(value: string) => emit('set', def.toKey, value)"
        />
      </fieldset>
    </template>
    <slot />
  </div>
</template>
