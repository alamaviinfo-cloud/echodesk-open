<script setup lang="ts">
import { useHistoryUndo } from "~/composables/useHistoryUndo";
import { camAnnounce } from "~/composables/useCamEcho";
import { Trash2 } from "lucide-vue-next";
import type { TaskBoardDetail, TaskCustomFieldDef } from "~/types";
import TaskBoardView from "~/components/tasks/TaskBoardView.vue";
import TaskQuickCreateSheet from "~/components/tasks/TaskQuickCreateSheet.vue";
import TaskBoardCamHeader from "~/components/tasks/cam/TaskBoardCamHeader.vue";

definePageMeta({ middleware: "auth" });

const { t } = useI18n();

const dialog = useConfirm();
const api = useApi();
const charity = useCharity();
const toast = useToast();
const undo = useHistoryUndo();
const route = useRoute();

const boardId = route.params.id as string;
// "Add task" opens the quick task sheet on this board.
const showQuickTask = ref(false);
const charityId = computed(() => charity.current.value?.id);
const board = ref<TaskBoardDetail | null>(null);
// Tenant: a board belongs to the charity it was opened in. A switch drops it and
// its open forms in the same tick and re-creates the view (keyed by the charity), so nothing of it stays on screen.
watch(charityId, () => {
  board.value = null;
  showFields.value = false;
  showQuickTask.value = false;
}, { flush: "sync" });

usePageTitle(computed(() => board.value?.name ?? t("tasks.title")));

const canManageBoards = computed(() => charity.hasPermission("tasks.manage_boards"));
const canManageTasks = computed(() => charity.hasPermission("tasks.manage"));

// Changes made outside the view (custom fields) refresh the board in place —
// remounting it would drop the open task, scroll position and drafts.
const boardView = ref<InstanceType<typeof TaskBoardView> | null>(null);
const refreshBoard = () => boardView.value?.refresh();

const showFields = ref(false);
const fieldDraft = reactive({ name: "", field_type: "text" as TaskCustomFieldDef["field_type"], optionsRaw: "" });

async function addField() {
  if (!fieldDraft.name.trim() || !board.value) return;
  try {
    await api.post(`/charities/${charityId.value}/task-boards/${boardId}/custom-fields`, {
      name: fieldDraft.name.trim(),
      field_type: fieldDraft.field_type,
      options: fieldDraft.field_type === "select"
        ? fieldDraft.optionsRaw.split(",").map((o) => o.trim()).filter(Boolean)
        : [],
      sort_order: board.value.custom_fields.length,
    });
    Object.assign(fieldDraft, { name: "", field_type: "text", optionsRaw: "" });
    void refreshBoard();
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}

async function removeField(fieldId: string) {
  if (!(await dialog.confirm({ message: t("tasks.deleteFieldConfirm"), danger: true, confirmText: t("common.delete") }))) return;
  try {
    await api.delete(`/charities/${charityId.value}/task-boards/${boardId}/custom-fields/${fieldId}`);
    void refreshBoard();
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}

function onLoaded(loaded: TaskBoardDetail) {
  board.value = loaded;
}

/** Renames in place (`TaskBoardCamTitle`). */
async function renameInPlace(name: string): Promise<boolean> {
  const next = name.trim();
  if (!next || !board.value) return false;
  try {
    await api.patch(`/charities/${charityId.value}/task-boards/${boardId}`, { name: next });
    board.value.name = next;
    return true;
  } catch (err) {
    toast.error(api.resolveError(err));
    return false;
  }
}

function onQuickTaskCreated(task: { id: string }) {
  showQuickTask.value = false;
  camAnnounce(task.id);
  void refreshBoard();
}

async function toggleArchive() {
  if (!board.value) return;
  try {
    await api.patch(`/charities/${charityId.value}/task-boards/${boardId}`, {
      is_archived: !board.value.is_archived,
    });
    board.value.is_archived = !board.value.is_archived;
    await undo.changed(t(board.value.is_archived ? "tasks.archivedToast" : "tasks.unarchivedToast"), "tasks.TaskBoard", boardId, refreshBoard);
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}
</script>

<template>
  <div>
    <TaskBoardCamHeader
      :board="board"
      :can-manage-boards="canManageBoards"
      :can-manage-tasks="canManageTasks"
      :rename="renameInPlace"
      @add-task="showQuickTask = true"
      @fields="showFields = true"
      @archive="toggleArchive"
    />

    <TaskBoardView
      v-if="charityId"
      :key="charityId"
      ref="boardView"
      :charity-id="charityId"
      :board-id="boardId"
      @loaded="onLoaded"
    />

    <TaskQuickCreateSheet
      v-if="charityId"
      :key="charityId"
      :open="showQuickTask"
      :charity-id="charityId"
      :board-id="boardId"
      @close="showQuickTask = false"
      @created="onQuickTaskCreated"
    />

    <UiModal :open="showFields" :title="t('tasks.customFields')" @close="showFields = false">
      <div class="space-y-4">
        <p class="text-sm text-muted-foreground">{{ t("tasks.customFieldsHint") }}</p>
        <div v-if="board?.custom_fields?.length" class="space-y-1.5">
          <div
            v-for="field in board.custom_fields"
            :key="field.id"
            class="flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm"
          >
            <span class="font-medium flex-1 truncate">{{ field.name }}</span>
            <UiBadge>{{ t(`tasks.fieldType.${field.field_type}`) }}</UiBadge>
            <UiIconButton size="sm" variant="danger" :label="t('tasks.deleteFieldNamed', { name: field.name })" @click="removeField(field.id)">
              <Trash2 class="size-4" />
            </UiIconButton>
          </div>
        </div>
        <div class="rounded-lg border border-dashed border-slate-300 p-3 space-y-2">
          <div class="grid grid-cols-12 gap-2">
            <UiInput v-model="fieldDraft.name" :placeholder="t('tasks.fieldNamePlaceholder')" :aria-label="t('tasks.fieldNamePlaceholder')" class="col-span-7" />
            <select v-model="fieldDraft.field_type" class="ui-select col-span-5" :aria-label="t('tasks.fieldTypeLabel')">
              <option value="text">{{ t("tasks.fieldType.text") }}</option>
              <option value="number">{{ t("tasks.fieldType.number") }}</option>
              <option value="select">{{ t("tasks.fieldType.select") }}</option>
              <option value="date">{{ t("tasks.fieldType.date") }}</option>
            </select>
          </div>
          <UiInput
            v-if="fieldDraft.field_type === 'select'"
            v-model="fieldDraft.optionsRaw"
            :placeholder="t('tasks.optionsPlaceholder')"
          />
          <UiButton size="sm" variant="outline" :disabled="!fieldDraft.name.trim()" @click="addField">
            {{ t("common.add") }}
          </UiButton>
        </div>
      </div>
    </UiModal>

  </div>
</template>
