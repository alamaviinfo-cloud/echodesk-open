<script setup lang="ts">
import { ChevronDown, SlidersHorizontal } from "lucide-vue-next";
import { useCamUi } from "~/composables/useCamUi";
import { FILTER_CHIP_CLASS, FILTER_CHIP_OFF, FILTER_CHIP_ON } from "~/utils/filterBar";

/**
 * The trigger of a dropdown filter chip (UiFilterBar on wide screens): "Label ▾" while empty, "Label: value" and
 * pressed once set. `more` is the dashed "More" chip, with the number of its filled fields.
 */
const props = defineProps<{ label: string; value?: string; count?: number; more?: boolean; attrs: Record<string, unknown> }>();
defineEmits<{ click: [] }>();
const cam = useCamUi();
const pressed = () => !!props.value || !!props.count;
</script>

<template>
  <button
    type="button"
    v-bind="attrs"
    :aria-pressed="pressed()"
    :class="[cam ? 'cam-chip inline-flex items-center' : [FILTER_CHIP_CLASS, pressed() ? FILTER_CHIP_ON : FILTER_CHIP_OFF], more && 'border-dashed']"
    @click="$emit('click')"
  >
    <SlidersHorizontal v-if="more" class="size-3.5 shrink-0" aria-hidden="true" />
    <span class="max-w-[16rem] truncate">{{ value ? `${label}: ${value}` : label }}</span>
    <span v-if="count" class="inline-grid min-w-5 place-items-center rounded-full bg-v2-brand-text px-v2-4 text-v2-caption leading-5 text-v2-surface" data-testid="filter-chip-count">{{ count }}</span>
    <ChevronDown v-if="!more" class="size-3.5 shrink-0 opacity-70" aria-hidden="true" />
  </button>
</template>
