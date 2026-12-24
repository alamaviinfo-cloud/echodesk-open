<script setup lang="ts">
import { computed } from "vue";
import { Check } from "lucide-vue-next";
import UiDropdown from "~/components/ui/Dropdown.vue";
import UiDropdownItem from "~/components/ui/DropdownItem.vue";
import UiFilterChipButton from "~/components/ui/FilterChipButton.vue";
import { useLocaleDir } from "~/composables/useLocaleDir";
import { toggleChip, valueList, type FilterOption, type FilterValue } from "~/utils/filterBar";

/**
 * A select filter, or a long chip group, as one dropdown chip (UiFilterBar on wide screens). One choice closes the
 * menu; a `multiple` group keeps it open and the chip says how many are chosen. The first item clears the filter.
 */
const props = defineProps<{ id: string; label: string; options: FilterOption[]; value: FilterValue | undefined; multiple?: boolean; allLabel?: string }>();
const emit = defineEmits<{ set: [value: FilterValue | undefined] }>();
const { t } = useI18n();
// The menu opens from the chip's start edge: from the right in Arabic.
const dir = useLocaleDir();

const chosen = computed(() => valueList(props.value));
/** A value from the URL that is not among the options is shown as itself, so a counted filter is never blank. */
const shown = computed(() => {
  const missing = chosen.value.filter((v) => !props.options.some((o) => o.value === v));
  return [...props.options, ...missing.map((value) => ({ value, label: value }))];
});
const valueText = computed(() => {
  if (chosen.value.length > 1) return t("ui.filterBar.selectedCount", { n: chosen.value.length });
  const one = chosen.value[0];
  return one ? shown.value.find((o) => o.value === one)?.label ?? one : "";
});

function choose(value: string) {
  emit("set", props.multiple ? toggleChip(props.value, value, true) : value);
}
</script>

<template>
  <UiDropdown :align="dir === 'rtl' ? 'right' : 'left'" width-class="w-max min-w-[12rem] max-w-[20rem]">
    <template #trigger="{ toggle, attrs }">
      <UiFilterChipButton :label="label" :value="valueText" :attrs="{ ...attrs, 'data-testid': `filter-${id}` }" @click="toggle" />
    </template>
    <UiDropdownItem :checked="chosen.length === 0" :active="chosen.length === 0" :data-testid="`filter-${id}-all`" @select="emit('set', undefined)">
      <span class="flex-1">{{ allLabel ?? t("ui.filterBar.all") }}</span>
      <Check v-if="chosen.length === 0" class="size-4 shrink-0" aria-hidden="true" />
    </UiDropdownItem>
    <UiDropdownItem
      v-for="option in shown"
      :key="option.value"
      :checked="chosen.includes(option.value)"
      :checkbox="multiple"
      :keep-open="multiple"
      :active="chosen.includes(option.value)"
      :data-testid="`filter-${id}-${option.value}`"
      @select="choose(option.value)"
    >
      <span class="flex-1">{{ option.label }}</span>
      <Check v-if="chosen.includes(option.value)" class="size-4 shrink-0" aria-hidden="true" />
    </UiDropdownItem>
  </UiDropdown>
</template>
