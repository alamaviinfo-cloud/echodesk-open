<script setup lang="ts">
import type { AssessmentVersionRow } from "~/types/assessments";

/** Every version of the household (newest first); the shown one is marked, the others open. */
defineProps<{ versions: AssessmentVersionRow[]; currentId: string }>();
const { t } = useI18n();
const fmt = useFormat();
</script>

<template>
  <ol class="divide-y divide-border rounded-v2-md border border-v2-border" data-testid="assessment-versions">
    <li v-for="row in versions" :key="row.id" class="flex flex-wrap items-center gap-v2-8 px-v2-12 py-v2-8 text-sm">
      <span v-if="row.id === currentId" class="font-semibold" aria-current="page">v{{ row.version }} · {{ row.code }}</span>
      <NuxtLink v-else :to="`/assessments/${row.id}`" class="font-medium underline-offset-2 hover:underline">v{{ row.version }} · {{ row.code }}</NuxtLink>
      <span class="text-v2-muted">{{ row.visit_date ? fmt.date(row.visit_date) : fmt.date(row.created_at) }} · {{ t(`assessments.choices.source.${row.source}`) }}</span>
      <UiStatusBadge v-if="row.is_latest" class="ms-auto" family="active" :label="t('assessments.detail.latest')" />
    </li>
  </ol>
</template>
