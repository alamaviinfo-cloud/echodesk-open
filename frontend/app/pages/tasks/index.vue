<script setup lang="ts">
import type { TaskBoardDetail, TaskBoardListItem } from "~/types";
import { BOARD_SWATCHES } from "~/utils/taskUi";
import { tasksOpensOnMine } from "~/utils/home";
import TasksCamLayout from "~/components/tasks/cam/TasksCamLayout.vue";

definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const api = useApi();
const charity = useCharity();
const toast = useToast();
const router = useRouter();
usePageTitle(computed(() => t("tasks.title")));

// The page opens on the person's own tasks unless the address asks for a view or the person comes back from inside the
// tasks pages.
const route = useRoute();
const previousPath = (router as { options?: { history?: { state?: { back?: unknown } } } }).options?.history?.state?.back;
if (tasksOpensOnMine(route.query ?? {}, typeof previousPath === "string" ? previousPath : null)) {
  void navigateTo("/tasks/me", { replace: true });
}

const boards = ref<TaskBoardListItem[]>([]);
const loading = ref(true);
const loadFailed = ref(false);
const includeArchived = ref(false);
const showCreate = ref(false);
const creating = ref(false);
const draft = reactive({ name: "", description: "", color: "slate" });

const charityId = computed(() => charity.current.value?.id);
const canManageBoards = computed(() => charity.hasPermission("tasks.manage_boards"));

// Tenant: a switch empties the boards in the same tick and an answer asked for the
// charity before is dropped, so no board of one organization shows under another.
let request = 0;
watch(charityId, () => {
  request++;
  boards.value = [];
  showCreate.value = false;
}, { flush: "sync" });
watch(charityId, (id) => { if (id) void refresh(); }, { immediate: true });
watch(includeArchived, () => refresh());

async function refresh() {
  if (!charityId.value) return;
  const url = `/charities/${charityId.value}/task-boards${includeArchived.value ? "?include_archived=true" : ""}`;
  const mine = ++request;
  loading.value = true;
  loadFailed.value = false;
  try {
    const fresh = await api.get<TaskBoardListItem[]>(url);
    if (mine !== request) return;
    boards.value = fresh;
  } catch (err) {
    if (mine !== request) return;
    loadFailed.value = true;
    toast.error(api.resolveError(err));
  } finally {
    if (mine === request) loading.value = false;
  }
}

async function createBoard() {
  if (!draft.name.trim()) return;
  creating.value = true;
  try {
    const board = await api.post<TaskBoardDetail>(`/charities/${charityId.value}/task-boards`, draft);
    showCreate.value = false;
    Object.assign(draft, { name: "", description: "", color: "slate" });
    void router.push(`/tasks/board/${board.id}`);
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    creating.value = false;
  }
}

const COLORS = ["slate", "blue", "emerald", "amber", "rose", "violet", "teal", "orange"];
</script>

<template>
  <div>
    <TasksCamLayout
      v-model:archived="includeArchived"
      :boards="boards"
      :loading="loading"
      :load-failed="loadFailed"
      :filtered="includeArchived"
      :can-create="canManageBoards"
      @create="showCreate = true"
      @retry="refresh"
      @clear="includeArchived = false"
    />

    <UiModal :open="showCreate" :title="t('tasks.createBoard')" @close="showCreate = false">
      <form class="space-y-4" @submit.prevent="createBoard">
        <UiFormField :label="t('common.name')" required>
          <UiInput v-model="draft.name" :placeholder="t('tasks.boardNamePlaceholder')" />
        </UiFormField>
        <UiFormField :label="t('common.description')">
          <UiTextarea v-model="draft.description" :rows="2" />
        </UiFormField>
        <fieldset>
          <legend class="mb-1.5 text-sm font-medium">{{ t("tasks.color") }}</legend>
          <div class="flex flex-wrap gap-2">
            <button
              v-for="c in COLORS"
              :key="c"
              type="button"
              :data-testid="`color-${c}`"
              :aria-pressed="draft.color === c"
              :aria-label="t(`tasks.colors.${c}`)"
              :title="t(`tasks.colors.${c}`)"
              class="grid size-8 place-items-center rounded-lg ring-offset-2 transition-transform duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              :class="[BOARD_SWATCHES[c], draft.color === c ? 'scale-110 ring-2 ring-slate-900' : 'hover:scale-105']"
              @click="draft.color = c"
            >
              <span v-if="draft.color === c" class="size-2 rounded-full bg-white" aria-hidden="true" />
            </button>
          </div>
        </fieldset>
        <div class="flex justify-end gap-2">
          <UiButton variant="outline" type="button" @click="showCreate = false">{{ t("common.cancel") }}</UiButton>
          <UiButton type="submit" :loading="creating" :disabled="!draft.name.trim()">{{ t("common.create") }}</UiButton>
        </div>
      </form>
    </UiModal>
  </div>
</template>
