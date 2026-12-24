<script setup lang="ts">
import type { MyTaskItem } from "~/types";
import HomeCamQueueRow from "~/components/home/HomeCamQueueRow.vue";

/** "Next up": my first open tasks as one ordered list on the sheet; the late ones come first. */
const props = defineProps<{ rows: MyTaskItem[]; done: ReadonlySet<string>; open: number }>();
const emit = defineEmits<{ complete: [task: MyTaskItem]; undo: [task: MyTaskItem] }>();

const { t } = useI18n();
const more = computed(() => Math.max(0, props.open - props.rows.filter((task) => !props.done.has(task.id)).length));
</script>

<template>
  <section aria-labelledby="home-queue-title" data-testid="home-queue">
    <div class="flex flex-wrap items-baseline gap-x-v2-12 gap-y-v2-4">
      <h2 id="home-queue-title" class="text-v2-title-sm font-v2-strong text-v2-strong">{{ t("home.cam.queueTitle") }}</h2>
      <span v-if="open" class="text-v2-body-sm tabular-nums text-v2-muted" data-testid="home-queue-count">{{ t("home.cam.count", { n: open }, open) }}</span>
      <span class="flex-1" />
      <NuxtLink to="/tasks/me" class="text-v2-body-sm font-v2-strong text-v2-brand-text hover:underline">{{ t("home.waiting.seeAllTasks") }}</NuxtLink>
    </div>
    <ol v-if="rows.length" class="mt-v2-4 divide-y divide-v2-border">
      <HomeCamQueueRow v-for="task in rows" :key="task.id" :task="task" :done="done.has(task.id)" @complete="emit('complete', task)" @undo="emit('undo', task)" />
    </ol>
    <p v-else class="mt-v2-8 text-v2-body text-v2-muted" data-testid="home-queue-empty">{{ t("home.cam.empty") }}</p>
    <NuxtLink v-if="more" to="/tasks/me" class="mt-v2-8 inline-flex text-v2-body-sm font-v2-strong text-v2-brand-text hover:underline" data-testid="home-queue-more">
      {{ t("home.waiting.more", { count: more }) }}
    </NuxtLink>
  </section>
</template>
