<script setup lang="ts">
import type { RouteLocationRaw } from "vue-router";

/** One fact of a Cam record panel: a label, its value and, when the viewer may open it, a link. */
export interface PanelFact {
  key: string; label: string; value: string; to?: RouteLocationRaw; /** Figures: tabular digits. */ numeric?: boolean;
  /** The server withheld the value from this role: the locked "Gizli" pill, never "—". */ hidden?: boolean;
}

/**
 * The label · value rows under a record panel's headline (the pattern of `ProjectPanelBody`), flat on the sheet
 * between two hairlines. Logical alignment only (right to left).
 */
defineProps<{ facts: PanelFact[] }>();
</script>

<template>
  <dl v-if="facts.length" class="divide-y divide-v2-border border-y border-v2-border">
    <div v-for="fact in facts" :key="fact.key" class="flex items-baseline justify-between gap-v2-12 py-v2-8 text-v2-body-sm" :data-fact="fact.key">
      <dt class="shrink-0 text-v2-muted">{{ fact.label }}</dt>
      <dd class="min-w-0 truncate text-end text-v2-text" :class="fact.numeric ? 'tabular-nums' : undefined">
        <UiHiddenValue v-if="fact.hidden" />
        <NuxtLink v-else-if="fact.to" :to="fact.to" class="text-v2-brand-text hover:underline">{{ fact.value }}</NuxtLink>
        <template v-else>{{ fact.value }}</template>
      </dd>
    </div>
  </dl>
</template>
