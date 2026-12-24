<script setup lang="ts">
import type { TaskDetail } from "~/types";
import { canCompleteTask, useCheckPop } from "~/utils/taskUi";
import TaskCompleteToggle from "./TaskCompleteToggle.vue";

// Subtasks of a top-level task: tick them off in place, add new ones inline.
const props = defineProps<{ charityId: string; task: TaskDetail; canManage: boolean }>();

const emit = defineEmits<{
  /** The parent must reload (counts, possibly its own state). */
  changed: [];
  "open-task": [id: string];
}>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const { celebrateAt } = useCelebrate();
const { poppingId, pop } = useCheckPop();
const charity = useCharity();

const draft = ref("");
const adding = ref(false);
// Optimistic ticks until the reloaded parent arrives with the server state.
const pending = reactive<Record<string, boolean>>({});

watch(
  () => props.task.subtasks,
  () => {
    for (const id of Object.keys(pending)) delete pending[id];
  },
);

const subtasks = computed(() =>
  props.task.subtasks.map((s) => ({
    ...s,
    is_completed: pending[s.id] ?? s.is_completed,
    canComplete: canCompleteTask(s, charity.permissions.value?.membership_id, props.canManage),
  })),
);
const doneCount = computed(() => subtasks.value.filter((s) => s.is_completed).length);

async function toggle(subtaskId: string, completed: boolean, event: MouseEvent) {
  pending[subtaskId] = completed;
  if (completed) {
    pop(subtaskId);
    celebrateAt(event);
  }
  try {
    await api.post(`/charities/${props.charityId}/tasks/${subtaskId}/complete`, { completed });
    emit("changed");
  } catch (err) {
    delete pending[subtaskId];
    toast.error(api.resolveError(err));
  }
}

async function add() {
  const title = draft.value.trim();
  if (!title || adding.value) return;
  adding.value = true;
  try {
    await api.post(`/charities/${props.charityId}/tasks`, {
      board_id: props.task.board_id,
      parent_id: props.task.id,
      title,
    });
    draft.value = "";
    emit("changed");
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    adding.value = false;
  }
}
</script>

<template>
  <section data-testid="task-subtasks">
    <h3 class="mb-1.5 text-xs font-semibold uppercase text-muted-foreground">
      {{ t("tasks.subtasks") }}
      <span v-if="subtasks.length" class="normal-case text-slate-500">({{ doneCount }}/{{ subtasks.length }})</span>
    </h3>
    <ul class="space-y-1">
      <li v-for="sub in subtasks" :key="sub.id" class="flex items-center gap-2">
        <TaskCompleteToggle
          size="sm"
          :completed="sub.is_completed"
          :title="sub.title"
          :pop="poppingId === sub.id"
          :disabled="!sub.canComplete"
          :disabled-reason="t('tasks.completeNotAllowed')"
          @toggle="(e) => toggle(sub.id, !sub.is_completed, e)"
        />
        <button
          type="button"
          class="flex-1 truncate rounded text-left text-sm hover:text-primary-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          :class="sub.is_completed ? 'text-slate-500 line-through' : ''"
          @click="emit('open-task', sub.id)"
        >
          {{ sub.title }}
        </button>
      </li>
    </ul>
    <form v-if="canManage" class="mt-1.5 flex gap-1.5" @submit.prevent="add">
      <UiInput v-model="draft" :placeholder="t('tasks.subtaskPlaceholder')" :aria-label="t('tasks.subtaskPlaceholder')" class="h-8 text-sm" />
      <UiButton type="submit" size="sm" variant="outline" data-testid="subtask-add" :loading="adding" :disabled="!draft.trim()">
        {{ t("common.add") }}
      </UiButton>
    </form>
  </section>
</template>
