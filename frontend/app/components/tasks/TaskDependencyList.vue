<script setup lang="ts">
import { Link2, X } from "lucide-vue-next";
import type { TaskBoardDetail, TaskDetail } from "~/types";

// "Blocked by" / "blocks" links between tasks of the same board.
const props = defineProps<{
  charityId: string;
  task: TaskDetail;
  board?: TaskBoardDetail | null;
  canManage: boolean;
}>();

const emit = defineEmits<{ updated: [task: TaskDetail]; "open-task": [id: string] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();

const pick = ref("");
const adding = ref(false);
const removingId = ref<string | null>(null);

const base = computed(() => `/charities/${props.charityId}/tasks/${props.task.id}/dependencies`);

const options = computed(() => {
  if (!props.board) return [];
  const excluded = new Set([props.task.id, ...props.task.blocked_by.map((b) => b.id)]);
  return props.board.tasks.filter((x) => !x.parent_id && !excluded.has(x.id));
});

const visible = computed(
  () => props.task.blocked_by.length > 0 || props.task.blocking.length > 0 || (props.canManage && options.value.length > 0),
);

async function add() {
  if (!pick.value || adding.value) return;
  adding.value = true;
  try {
    emit("updated", await api.post<TaskDetail>(base.value, { blocked_by_id: pick.value }));
    pick.value = "";
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    adding.value = false;
  }
}

async function remove(blockedById: string) {
  if (removingId.value) return;
  removingId.value = blockedById;
  try {
    emit("updated", await api.delete<TaskDetail>(`${base.value}/${blockedById}`));
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    removingId.value = null;
  }
}
</script>

<template>
  <section v-if="visible" data-testid="task-dependencies">
    <h3 class="mb-1.5 text-xs font-semibold uppercase text-muted-foreground">{{ t("tasks.dependencies") }}</h3>
    <ul class="space-y-1">
      <li v-for="dep in task.blocked_by" :key="dep.id" class="flex items-center gap-2 text-sm">
        <Link2 class="size-3.5 shrink-0 text-amber-600" aria-hidden="true" />
        <span class="text-xs text-muted-foreground">{{ t("tasks.blockedBy") }}</span>
        <button
          type="button"
          class="truncate rounded hover:text-primary-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          :class="dep.is_completed ? 'text-slate-500 line-through' : ''"
          @click="emit('open-task', dep.id)"
        >
          {{ dep.title }}
        </button>
        <UiIconButton
          v-if="canManage"
          size="sm"
          variant="danger"
          class="ml-auto"
          data-testid="dependency-remove"
          :label="t('tasks.removeDependency', { title: dep.title })"
          :disabled="removingId === dep.id"
          @click="remove(dep.id)"
        >
          <X class="size-3.5" />
        </UiIconButton>
      </li>
      <li v-for="dep in task.blocking" :key="dep.id" class="flex items-center gap-2 text-sm">
        <Link2 class="size-3.5 shrink-0 text-blue-500" aria-hidden="true" />
        <span class="text-xs text-muted-foreground">{{ t("tasks.blocks") }}</span>
        <button
          type="button"
          class="truncate rounded hover:text-primary-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          @click="emit('open-task', dep.id)"
        >
          {{ dep.title }}
        </button>
      </li>
    </ul>
    <form v-if="canManage && options.length" class="mt-1.5 flex gap-1.5" @submit.prevent="add">
      <select v-model="pick" class="ui-select ui-select-sm flex-1" :aria-label="t('tasks.pickBlocker')">
        <option value="">{{ t("tasks.pickBlocker") }}</option>
        <option v-for="opt in options" :key="opt.id" :value="opt.id">{{ opt.title }}</option>
      </select>
      <UiButton type="submit" size="sm" variant="outline" :loading="adding" :disabled="!pick">{{ t("common.add") }}</UiButton>
    </form>
  </section>
</template>
