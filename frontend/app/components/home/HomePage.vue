<script setup lang="ts">
import { useFreshOnFocus } from "~/composables/useFreshOnFocus";
import { useMyTaskList } from "~/composables/useMyTaskList";
import { usePageRefresh } from "~/composables/usePageRefresh";
import type { MyTaskItem } from "~/types";
import { todayIso } from "~/utils/date";
import { HOME_QUEUE_MAX, homeGreeting } from "~/utils/home";
import { groupMyTasks } from "~/utils/myTasks";
import HomeCamQueue from "~/components/home/HomeCamQueue.vue";
import HomeQuickActions from "~/components/home/HomeQuickActions.vue";

/**
 * The home page: a greeting with one opening sentence and one primary action (open the first piece of work), my own
 * open tasks as a queue that is finished in place, then the quick actions.
 */
const { t } = useI18n();
const fmt = useFormat();
const charity = useCharity();
const { user } = useCurrentUser();
const list = useMyTaskList();
usePageRefresh(list.refresh);
useFreshOnFocus(list.refresh);

const heading = computed(() => new Intl.DateTimeFormat(fmt.tag.value, { weekday: "long", day: "numeric", month: "long" }).format(new Date()));
const greeting = computed(() => {
  const part = homeGreeting(new Date().getHours());
  const name = user.value?.first_name?.trim();
  return name ? t(`home.cam.greeting.${part}`, { name }) : t(`home.cam.greetingPlain.${part}`);
});

const seesTasks = computed(() => charity.hasPermission("tasks.view"));
// Tasks finished here keep their folded line, in place, until the page is left.
const done = reactive(new Set<string>());
const ordered = computed(() => groupMyTasks(list.tasks.value, todayIso()).flatMap((group) => group.tasks));
const rows = computed(() => ordered.value.filter((task) => !task.is_completed || done.has(task.id)).slice(0, HOME_QUEUE_MAX));
const open = computed(() => ordered.value.filter((task) => !task.is_completed));
const late = computed(() => open.value.filter((task) => !!task.due_date && task.due_date < todayIso()).length);
const next = computed(() => open.value[0] ?? null);
const lead = computed(() => {
  if (!seesTasks.value || !list.loaded.value) return "";
  const total = open.value.length;
  if (!total) return t("home.cam.empty");
  const waiting = t("home.cam.lead", { n: total }, total);
  if (!late.value) return waiting;
  return `${waiting} ${late.value >= total ? t("home.cam.leadAllLate") : t("home.cam.leadLate", { n: late.value }, late.value)}`;
});

async function complete(task: MyTaskItem) {
  done.add(task.id);
  if (!(await list.setCompleted(task, true, undefined, false, false))) done.delete(task.id);
}
async function undo(task: MyTaskItem) {
  if (await list.setCompleted(task, false, undefined, false, false)) done.delete(task.id);
}
const openNext = () => next.value && navigateTo(`/tasks/me?task=${next.value.id}`);
</script>

<template>
  <div data-testid="home-page">
    <PageHeader :title="greeting" :eyebrow="heading">
      <template v-if="lead" #meta><span data-testid="home-lead">{{ lead }}</span></template>
      <template v-if="next" #actions><UiButton data-testid="home-queue-next" @click="openNext">{{ t("home.cam.openNext") }}</UiButton></template>
    </PageHeader>

    <div class="space-y-10">
      <template v-if="seesTasks">
        <UiSkeletonList v-if="!list.loaded.value && !list.loadFailed.value" :rows="4" />
        <UiErrorState v-else-if="!list.loaded.value" compact :retrying="list.loading.value" data-testid="home-error" @retry="list.refresh" />
        <HomeCamQueue v-else :rows="rows" :done="done" :open="open.length" @complete="complete" @undo="undo" />
      </template>
      <AppInstallCard />
      <HomeQuickActions />
    </div>
  </div>
</template>
