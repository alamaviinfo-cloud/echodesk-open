<script setup lang="ts">
import type { TaskActivityEntry } from "~/types";

/** What happened to a task, newest last (created, assigned, completed …). */
defineProps<{ activity: TaskActivityEntry[] }>();

const { t } = useI18n();
const format = useFormat();
</script>

<template>
  <ul class="space-y-1.5">
    <li v-for="(a, i) in activity" :key="i" class="text-xs text-slate-600">
      <span class="font-medium text-slate-700">{{ a.actor_name || "—" }}</span>
      {{ t(`tasks.activity.${a.type}`) }}
      <time class="text-slate-500" :datetime="a.created_at" :title="format.dateTime(a.created_at)">· {{ format.relative(a.created_at) }}</time>
    </li>
    <li v-if="!activity.length" class="text-xs text-slate-500">{{ t("tasks.noActivity") }}</li>
  </ul>
</template>
