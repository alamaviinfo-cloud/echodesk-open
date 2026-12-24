<script setup lang="ts">
import { computed, nextTick, ref } from "vue";
import { CalendarDays, Flag, Kanban, Plus, User } from "lucide-vue-next";
import type { TaskBoardListItem, TaskDetail } from "~/types";
import { todayIso } from "~/utils/date";
import { isClient } from "~/utils/env";
import { parseTaskSentence, type SentencePerson } from "~/utils/taskSentence";

/**
 * Add a task by writing a sentence: one line, Enter adds it. While typing, what was understood shows as chips (day,
 * person, board, priority); the rest is the title (`utils/taskSentence.ts`). Assigned to me unless an @person was
 * understood; the board is the one named with #, else the last board used for a quick task, else the first one, the same
 * memory as `TaskQuickCreateSheet`. People and boards are read once, on first focus.
 */
const props = defineProps<{ charityId: string }>();
const emit = defineEmits<{ created: [task: TaskDetail] }>();

const { t } = useI18n();
const api = useApi();
const charity = useCharity();
const toast = useToast();
const fmt = useFormat();
const LAST_BOARD_KEY = "tasks:quick-board";

const text = ref("");
const input = ref<HTMLInputElement | null>(null);
const saving = ref(false);
const people = ref<SentencePerson[]>([]);
const boards = ref<TaskBoardListItem[]>([]);
let loaded: Promise<void> | null = null;

const parsed = computed(() => parseTaskSentence(text.value, todayIso(), people.value, boards.value));
const chips = computed(() => {
  const p = parsed.value;
  const out: Array<{ key: string; icon: typeof Plus; label: string }> = [];
  if (p.dueDate) out.push({ key: "due", icon: CalendarDays, label: fmt.date(p.dueDate) });
  if (p.person) out.push({ key: "person", icon: User, label: p.person.name });
  if (p.board) out.push({ key: "board", icon: Kanban, label: p.board.name });
  if (p.priority) out.push({ key: "priority", icon: Flag, label: t(`tasks.priority.${p.priority}`) });
  return out;
});

function load(): Promise<void> {
  loaded ??= Promise.all([
    api.get<Array<{ id: string; user_name: string }>>(`/charities/${props.charityId}/members`)
      .then((list) => { people.value = list.map((m) => ({ id: m.id, name: m.user_name })); })
      .catch(() => { /* no @person matching: the word stays in the title */ }),
    api.get<TaskBoardListItem[]>(`/charities/${props.charityId}/task-boards`).then((list) => { boards.value = list; }),
  ]).then(() => undefined).catch((err) => {
    loaded = null;
    toast.error(api.resolveError(err));
  });
  return loaded;
}

function defaultBoardId(): string | null {
  let last: string | null = null;
  try {
    last = isClient ? localStorage.getItem(LAST_BOARD_KEY) : null;
  } catch { /* private browsing */ }
  const board = boards.value.find((b) => b.id === last) ?? boards.value[0];
  return board?.id ?? null;
}

async function submit() {
  if (saving.value || !text.value.trim()) return;
  saving.value = true;
  try {
    await load();
    const p = parsed.value;
    const boardId = p.board?.id ?? defaultBoardId();
    if (!p.title || !boardId) return;
    const me = charity.permissions.value?.membership_id ?? null;
    const assignee = p.person?.id ?? me;
    const task = await api.post<TaskDetail>(`/charities/${props.charityId}/tasks`, {
      board_id: boardId,
      title: p.title,
      due_date: p.dueDate,
      ...(p.priority ? { priority: p.priority } : {}),
      member_assignee_ids: assignee ? [assignee] : [],
    });
    text.value = "";
    emit("created", task);
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    saving.value = false;
    // Disabled while saving, so the field lost focus: give it back for the next line.
    void nextTick(() => input.value?.focus());
  }
}
</script>

<template>
  <form class="cam-sentence-add" autocomplete="off" data-testid="task-sentence-add" @submit.prevent="submit">
    <div class="flex items-center gap-v2-8">
      <UiSpinner v-if="saving" class="size-4 shrink-0" />
      <Plus v-else class="size-4 shrink-0 text-v2-muted" aria-hidden="true" />
      <input
        ref="input"
        v-model="text"
        class="min-w-0 flex-1 bg-transparent text-v2-body outline-none placeholder:text-v2-muted"
        :placeholder="t('tasks.cam.sentencePlaceholder')"
        :aria-label="t('tasks.cam.sentenceLabel')"
        aria-describedby="task-sentence-hint"
        :disabled="saving"
        enterkeyhint="done"
        data-testid="task-sentence-input"
        @focus="load"
      >
    </div>
    <p id="task-sentence-hint" class="mt-v2-4 flex flex-wrap items-center gap-v2-4 ps-v2-24 text-v2-caption text-v2-muted" aria-live="polite">
      <template v-if="text.trim() && chips.length">
        <span v-for="chip in chips" :key="chip.key" class="cam-sentence-chip inline-flex items-center gap-v2-4" :data-testid="`task-sentence-chip-${chip.key}`">
          <component :is="chip.icon" class="size-3" aria-hidden="true" /> {{ chip.label }}
        </span>
      </template>
      <span v-else-if="text.trim()">{{ t("tasks.cam.sentenceHint") }}</span>
    </p>
  </form>
</template>
