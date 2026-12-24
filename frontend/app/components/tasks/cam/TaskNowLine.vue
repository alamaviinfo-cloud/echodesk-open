<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from "vue";

/**
 * The glass design's "Now" line on Tasks: a thin accent rule with the clock where the late
 * tasks end and the ones still ahead begin. A task has a due day and no time, so "now" sits between the
 * groups. Decorative: the group titles already say the same thing to screen readers.
 */
const fmt = useFormat();
const { t } = useI18n();
const now = ref(new Date());
let timer: ReturnType<typeof setInterval> | undefined;
onMounted(() => { timer = setInterval(() => { now.value = new Date(); }, 30_000); });
onBeforeUnmount(() => clearInterval(timer));
</script>

<template>
  <div class="cam-now-line flex items-center gap-v2-8 text-v2-caption font-v2-strong" aria-hidden="true" data-testid="task-now-line">
    <span class="cam-now-dot" />
    <span class="whitespace-nowrap tabular-nums">{{ t("tasks.cam.now") }} {{ fmt.time(now) }}</span>
    <span class="cam-now-rule h-px flex-1" />
  </div>
</template>
