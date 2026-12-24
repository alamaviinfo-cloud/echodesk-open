<script setup lang="ts">
import type { RouteLocationRaw } from "vue-router";
import UiStatusBadge from "~/components/ui/StatusBadge.vue";
import type { StatusFamily } from "~/utils/status";

export interface DetailFact {
  label: string;
  value: string;
  to?: RouteLocationRaw;
}

/** The info strip of `DetailShell` right under the name: the status badge, then 4–6 key facts. */
defineProps<{ status?: { family: StatusFamily; label: string }; facts?: DetailFact[] }>();
</script>

<template>
  <div class="-mt-v2-12 mb-v2-16 flex flex-wrap items-center gap-x-v2-24 gap-y-v2-8" data-testid="detail-facts">
    <UiStatusBadge v-if="status" :family="status.family" :label="status.label" size="md" />
    <dl v-if="facts?.length" class="flex flex-wrap gap-x-v2-24 gap-y-v2-8">
      <div v-for="fact in facts" :key="fact.label" class="min-w-0">
        <dt class="text-v2-caption text-v2-muted">{{ fact.label }}</dt>
        <dd class="break-words text-v2-body-sm text-v2-text">
          <NuxtLink
            v-if="fact.to"
            :to="fact.to"
            class="rounded-v2-sm text-v2-brand-text hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >{{ fact.value }}</NuxtLink>
          <template v-else>{{ fact.value }}</template>
        </dd>
      </div>
    </dl>
  </div>
</template>
