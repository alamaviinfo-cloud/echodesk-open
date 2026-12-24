<script setup lang="ts">
import { defineAsyncComponent } from "vue";
import { camAnnounce } from "~/composables/useCamEcho";
import type { MyTaskItem, TaskDetail } from "~/types";
import { todayIso } from "~/utils/date";
import { filterMyTaskGroups, groupMyTasks, MY_TASK_FILTERS, myTaskFilterCounts, type MyTaskFilter } from "~/utils/myTasks";
import { useTaskQuery } from "~/utils/taskUi";
import { useMyTaskList } from "~/composables/useMyTaskList";
import { usePageRefresh } from "~/composables/usePageRefresh";
import TaskQuickCreateSheet from "~/components/tasks/TaskQuickCreateSheet.vue";
import MyTasksCamLayout from "~/components/tasks/cam/MyTasksCamLayout.vue";
import { useRecordPanel } from "~/composables/useRecordPanel";

definePageMeta({ middleware: "auth" });

// The panel (with its comments) is most of this page's code: it loads once the list shows, not before it.
const TaskDetailPanel = defineAsyncComponent(() => import("~/components/tasks/TaskDetailPanel.vue"));

const { t } = useI18n();
const charity = useCharity();
const route = useRoute();
const router = useRouter();
const toast = useToast();
// The menu entry, the phone tab and the large title all say the same: the trail ends there too.
usePageTitle(computed(() => t("tasks.title")));

const list = useMyTaskList();
const { tasks, loaded, loading, loadFailed, includeCompleted, charityId } = list;
usePageRefresh(list.refresh);
const openTaskId = useTaskQuery();
// `?task=` carries no charity: the panel shows a task only in the charity it was opened in (useRecordPanel), so a
// switch closes it in the same tick.
const taskPanel = useRecordPanel({ ids: () => tasks.value.map((task) => task.id), param: "task" });
const shownTaskId = computed(() => taskPanel.id.value || null);
const filter = useRouteTab<MyTaskFilter>("show", "all", MY_TASK_FILTERS);
const canManage = computed(() => charity.hasPermission("tasks.manage"));

// Counted locally so ticking a task updates the header at once.
const openCount = computed(() => tasks.value.filter((task) => !task.is_completed).length);
// A ticked row folds where it stands: a folded task keeps its group until the list is read again.
const folded = reactive(new Set<string>());
watch(charityId, () => folded.clear(), { flush: "sync" });
const grouped = computed(() => (folded.size ? tasks.value.map((task) => (folded.has(task.id) ? { ...task, is_completed: false } : task)) : tasks.value));
const groups = computed(() => groupMyTasks(grouped.value, todayIso()));
const visibleGroups = computed(() => filterMyTaskGroups(groups.value, filter.value));
const filterCounts = computed(() => myTaskFilterCounts(groups.value));

async function camToggle(task: MyTaskItem, origin: MouseEvent | Element) {
  if (task.is_completed && !folded.has(task.id)) {
    void list.setCompleted(task, false, origin, false, false);
    return;
  }
  folded.add(task.id);
  if (!(await list.setCompleted(task, true, origin, false, false))) folded.delete(task.id);
}

async function camUndo(task: MyTaskItem) {
  folded.delete(task.id);
  if (!(await list.setCompleted(task, false, undefined, false, false))) folded.add(task.id);
}

// `?new=1` (the + sheet) opens the quick create sheet once, then leaves the URL.
const creating = ref(false);
watch(() => route.query.new, (value) => {
  if (value !== "1") return;
  creating.value = canManage.value;
  const { new: _new, ...rest } = route.query;
  void router.replace({ query: rest });
}, { immediate: true });
watch(charityId, () => (creating.value = false), { flush: "sync" });

function onCreated(task: TaskDetail) {
  creating.value = false;
  toast.success(t("daily.tasks.created", { title: task.title }));
  camAnnounce(task.id);
  void list.refresh();
}

// A sentence can give the task to someone else; it then won't show in this list, so the toast says whose it is.
function onAdded(task: TaskDetail) {
  const me = charity.permissions.value?.membership_id;
  const other = (task.assignees ?? []).find((a) => a.membership_id && a.membership_id !== me);
  if (!other) return onCreated(task);
  toast.success(t("daily.tasks.createdFor", { title: task.title, name: other.name }));
  void list.refresh();
}
</script>

<template>
  <div>
  <MyTasksCamLayout
    v-model:filter="filter"
    :charity-id="charityId"
    v-model:include-completed="includeCompleted"
    :groups="groups"
    :visible-groups="visibleGroups"
    :counts="filterCounts"
    :open-count="openCount"
    :loaded="loaded"
    :loading="loading"
    :load-failed="loadFailed"
    :can-manage="canManage"
    :folded="folded"
    @toggle="camToggle"
    @undo="camUndo"
    @snooze="list.snooze"
    @open="(id: string) => (openTaskId = id)"
    @create="creating = true"
    @added="onAdded"
    @retry="list.refresh"
  />

    <TaskDetailPanel
      v-if="charityId"
      :key="charityId"
      :charity-id="charityId"
      :task-id="shownTaskId"
      @close="openTaskId = null"
      @changed="list.applyDetail"
      @created="list.refresh"
      @deleted="list.remove"
      @open-task="(id) => (openTaskId = id)"
    />
    <TaskQuickCreateSheet v-if="charityId && canManage" :key="`new:${charityId}`" :open="creating" :charity-id="charityId" @close="creating = false" @created="onCreated" />
  </div>
</template>
