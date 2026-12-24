<script setup lang="ts">
// Label–value pairs of a file section; an empty value shows as a dash (a withheld one never comes here).
export interface OrphanFact {
  label: string;
  value: string | number | null | undefined;
  testid?: string;
  wide?: boolean;
}

defineProps<{ items: OrphanFact[] }>();
</script>

<template>
  <dl class="grid grid-cols-1 gap-x-v2-24 gap-y-v2-12 sm:grid-cols-2">
    <div v-for="item in items" :key="item.label" :class="item.wide ? 'sm:col-span-2' : ''" :data-testid="item.testid">
      <dt class="text-v2-caption text-v2-muted">{{ item.label }}</dt>
      <dd class="whitespace-pre-line break-words text-v2-body text-v2-text">{{ item.value === null || item.value === undefined || item.value === "" ? "—" : item.value }}</dd>
    </div>
  </dl>
</template>
