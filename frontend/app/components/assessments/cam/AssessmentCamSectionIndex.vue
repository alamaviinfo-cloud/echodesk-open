<script setup lang="ts">
import type { StatusFamily } from "~/utils/status";

export interface SectionIndexItem {
  key: string;
  label: string;
  /** The section's state as a ring (form: empty / started / has an error), with its word for screen readers. */
  state?: { family: StatusFamily; word: string };
}

/**
 * The index of an assessment's sections (record page and office form): links
 * to `#assessment-section-<key>`. As a rail (record page) it is sticky beside the sections from `lg` and a scrolling
 * row of chips above them below it; `row` (the office form, one column) keeps a row at every width (wrapped from `md`).
 */
defineProps<{ items: SectionIndexItem[]; label: string; row?: boolean }>();
</script>

<template>
  <nav :aria-label="label" :class="row ? undefined : 'lg:sticky lg:top-v2-16'" data-testid="assessment-cam-index">
    <ol class="flex gap-v2-8 overflow-x-auto pb-v2-4" :class="row ? 'md:flex-wrap' : 'lg:flex-col lg:gap-v2-4 lg:overflow-visible lg:pb-0'">
      <li v-for="item in items" :key="item.key" class="shrink-0">
        <a
          :href="`#assessment-section-${item.key}`"
          class="cam-chip inline-flex items-center gap-v2-8" :class="row ? undefined : 'lg:w-full lg:justify-start'"
          :data-section="item.key"
          :data-state="item.state?.family"
        >
          <UiStatusRing v-if="item.state" :family="item.state.family" />
          <span class="truncate">{{ item.label }}</span>
          <span v-if="item.state" class="sr-only">{{ item.state.word }}</span>
        </a>
      </li>
    </ol>
  </nav>
</template>
