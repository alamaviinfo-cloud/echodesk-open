<script setup lang="ts">
import { computed } from "vue";

/**
 * Counts as horizontal bars (one series, one hue): label, bar, count and share as text, so nothing is told by
 * colour alone. The bar's length is the share of `base` (responses that answered).
 */
const props = defineProps<{ rows: { key: string; label: string; count: number }[]; base: number }>();
const fmt = useFormat();
const top = computed(() => Math.max(1, ...props.rows.map((r) => r.count)));
const share = (count: number) => (props.base ? (count / props.base) * 100 : 0);
</script>

<template>
  <ul class="space-y-2" data-testid="survey-bars">
    <li v-for="row in rows" :key="row.key" class="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 gap-y-1 text-sm" :title="`${row.label}: ${row.count}`">
      <span class="min-w-0 truncate text-foreground">{{ row.label }}</span>
      <span class="whitespace-nowrap tabular-nums text-muted-foreground"><span class="font-semibold text-foreground">{{ fmt.number(row.count) }}</span> · {{ fmt.percent(share(row.count)) }}</span>
      <div class="col-span-2 h-2 overflow-hidden rounded-full bg-control-track">
        <div class="h-full origin-left rounded-e bg-primary transition-transform duration-200 rtl:origin-right" :style="{ transform: `scaleX(${row.count / top})` }" />
      </div>
    </li>
  </ul>
</template>
