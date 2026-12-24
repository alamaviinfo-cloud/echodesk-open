<script setup lang="ts">
import { computed } from "vue";

/** Human-readable byte count in the UI language ("2,5 MB" / "2.5 MB"). */
const props = defineProps<{ bytes: number | null | undefined }>();

const fmt = useFormat();

const label = computed(() => {
  const bytes = props.bytes;
  if (bytes === null || bytes === undefined) return "—";
  if (bytes < 1024) return `${fmt.number(bytes)} B`;
  if (bytes < 1024 * 1024) return `${fmt.number(bytes / 1024, 0, 1)} KB`;
  return `${fmt.number(bytes / 1024 / 1024, 0, 1)} MB`;
});
</script>

<template>
  <span>{{ label }}</span>
</template>
