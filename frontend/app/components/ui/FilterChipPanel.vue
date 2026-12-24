<script setup lang="ts">
import UiDropdown from "~/components/ui/Dropdown.vue";
import UiFilterChipButton from "~/components/ui/FilterChipButton.vue";
import { useLocaleDir } from "~/composables/useLocaleDir";

/**
 * A chip that opens a small panel of fields (UiFilterBar on wide screens): a range's two boxes, or the dashed
 * "More" with the filters a page adds. A dialog named by the label; Esc closes it and focus returns to the chip.
 */
defineProps<{ id: string; label: string; value?: string; count?: number; more?: boolean }>();
const dir = useLocaleDir();
</script>

<template>
  <UiDropdown panel :label="label" :align="dir === 'rtl' ? 'right' : 'left'" width-class="w-72" max-height-class="max-h-[min(70vh,32rem)]">
    <template #trigger="{ toggle, attrs }">
      <UiFilterChipButton :label="label" :value="value" :count="count" :more="more" :attrs="{ ...attrs, 'data-testid': `filter-${id}` }" @click="toggle" />
    </template>
    <div class="space-y-v2-12 p-v2-8" :data-testid="`filter-${id}-panel`"><slot /></div>
  </UiDropdown>
</template>
