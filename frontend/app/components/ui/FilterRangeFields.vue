<script setup lang="ts">
import UiSelect from "~/components/ui/Select.vue";
import type { FilterDef, FilterModel, FilterValue } from "~/utils/filterBar";

type RangeDef = Extract<FilterDef, { type: "range" }>;

/** A range filter's two labelled boxes: in its chip's panel on wide screens, in the phone sheet as they are. */
defineProps<{ def: RangeDef; model: FilterModel }>();
const emit = defineEmits<{ set: [key: string, value: FilterValue | undefined] }>();
const text = (value: FilterValue | undefined) => (typeof value === "string" ? value : "");
</script>

<template>
  <label v-for="side in [{ key: def.minKey, label: def.minLabel }, { key: def.maxKey, label: def.maxLabel }]" :key="side.key" class="block space-y-v2-4" :data-testid="`filter-${side.key}-field`">
    <span class="text-v2-body-sm font-v2-strong text-v2-text">{{ side.label }}</span>
    <UiSelect
      :model-value="text(model[side.key])"
      :options="def.options"
      :placeholder="def.placeholder ?? ''"
      :aria-label="side.label"
      class="w-full"
      :data-testid="`filter-${side.key}`"
      @update:model-value="(value: string) => emit('set', side.key, value)"
    />
  </label>
</template>
