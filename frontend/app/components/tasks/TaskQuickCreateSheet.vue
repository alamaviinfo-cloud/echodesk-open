<script setup lang="ts">
import type { TaskBoardListItem, TaskDetail } from "~/types";
import { QUICK_DUE_CHOICES, quickDueDate, type QuickDue } from "~/utils/myTasks";
import { todayIso } from "~/utils/date";
import { isClient } from "~/utils/env";

/**
 * A new task in a few taps (`/tasks/me?new=1`, the + sheet): title, when (today / tomorrow / this week), assigned to me
 * by default, and the board (the last one used is remembered). `boardId`: a board page opens it on that board.
 */
const props = defineProps<{ open: boolean; charityId: string; boardId?: string }>();
const emit = defineEmits<{ close: []; created: [task: TaskDetail] }>();

const { t } = useI18n();
const api = useApi();
const charity = useCharity();
const toast = useToast();
const fmt = useFormat();
const LAST_BOARD_KEY = "tasks:quick-board";

const boards = ref<TaskBoardListItem[]>([]);
const boardsFailed = ref(false);
const saving = ref(false);
const form = reactive({ title: "", due: null as QuickDue | null, boardId: "", assignToMe: true });
const membershipId = computed(() => charity.permissions.value?.membership_id ?? null);
const dueDate = computed(() => (form.due ? quickDueDate(form.due, todayIso()) : null));
const canSave = computed(() => !!form.title.trim() && !!form.boardId && !saving.value);

function remembered(): string | null {
  try {
    return isClient ? localStorage.getItem(LAST_BOARD_KEY) : null;
  } catch {
    return null;
  }
}

async function loadBoards() {
  boardsFailed.value = false;
  try {
    boards.value = await api.get<TaskBoardListItem[]>(`/charities/${props.charityId}/task-boards`);
    const last = remembered();
    const wanted = [props.boardId, last].find((id) => !!id && boards.value.some((b) => b.id === id));
    form.boardId = wanted ?? boards.value[0]?.id ?? "";
  } catch (err) {
    boardsFailed.value = true;
    toast.error(api.resolveError(err));
  }
}

watch(() => props.open, (open) => {
  if (!open) return;
  Object.assign(form, { title: "", due: null, assignToMe: true });
  if (!boards.value.length) void loadBoards();
  else if (props.boardId && boards.value.some((b) => b.id === props.boardId)) form.boardId = props.boardId;
}, { immediate: true });

async function submit() {
  if (!canSave.value) return;
  saving.value = true;
  try {
    const task = await api.post<TaskDetail>(`/charities/${props.charityId}/tasks`, {
      board_id: form.boardId,
      title: form.title.trim(),
      due_date: dueDate.value,
      member_assignee_ids: form.assignToMe && membershipId.value ? [membershipId.value] : [],
    });
    try {
      if (isClient) localStorage.setItem(LAST_BOARD_KEY, form.boardId);
    } catch { /* private browsing: just not remembered */ }
    emit("created", task);
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <UiModal :open="open" :title="t('daily.tasks.newTitle')" size="sm" @close="emit('close')">
    <form id="task-quick-create" class="space-y-4" data-testid="task-quick-create" @submit.prevent="submit">
      <UiFormField :label="t('daily.tasks.titleLabel')" required>
        <UiInput v-model="form.title" :placeholder="t('daily.tasks.titlePlaceholder')" enterkeyhint="done" autocomplete="off" data-autofocus data-testid="quick-task-title" />
      </UiFormField>

      <fieldset>
        <legend class="mb-1.5 text-sm font-medium">{{ t("daily.tasks.when") }}</legend>
        <div class="flex flex-wrap gap-2">
          <button
            v-for="choice in QUICK_DUE_CHOICES"
            :key="choice"
            type="button"
            :aria-pressed="form.due === choice"
            :data-testid="`quick-due-${choice}`"
            class="inline-flex h-10 items-center rounded-full border px-4 text-sm font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring [@media(pointer:coarse)]:h-11"
            :class="form.due === choice ? 'border-primary-600 bg-primary-600 text-white' : 'border-border bg-card text-slate-700 hover:bg-muted active:bg-muted'"
            @click="form.due = form.due === choice ? null : choice"
          >
            {{ t(`daily.tasks.due.${choice}`) }}
          </button>
        </div>
        <p class="mt-1.5 text-xs text-slate-600" data-testid="quick-due-text">
          {{ dueDate ? fmt.date(dueDate, "long") : t("daily.tasks.noDue") }}
        </p>
      </fieldset>

      <UiFormField :label="t('daily.tasks.board')" :hint="t('daily.tasks.boardHint')">
        <UiSelect v-model="form.boardId" :disabled="!boards.length" data-testid="quick-task-board">
          <option v-for="b in boards" :key="b.id" :value="b.id">{{ b.name }}</option>
        </UiSelect>
      </UiFormField>
      <p v-if="boardsFailed" class="text-xs text-rose-700">{{ t("daily.tasks.boardsFailed") }}</p>

      <label v-if="membershipId" class="flex min-h-11 items-center gap-3 text-sm">
        <input v-model="form.assignToMe" type="checkbox" class="size-5 rounded border-slate-300" data-testid="quick-task-me" />
        {{ t("daily.tasks.assignToMe") }}
      </label>
    </form>

    <template #footer>
      <UiButton variant="outline" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
      <UiButton type="submit" form="task-quick-create" :disabled="!canSave" :loading="saving" data-testid="quick-task-save">
        {{ t("daily.tasks.add") }}
      </UiButton>
    </template>
  </UiModal>
</template>
