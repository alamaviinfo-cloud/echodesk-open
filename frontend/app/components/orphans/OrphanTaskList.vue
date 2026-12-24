<script setup lang="ts">
import { ref } from "vue";
import type { OrphanTask } from "~/types/orphanWorkflow";
import { useOrphanMonitoring } from "~/composables/useOrphanMonitoring";
import { noteError } from "~/utils/orphanWorkflow";
import OrphanTaskCloseForm from "~/components/orphans/OrphanTaskCloseForm.vue";

// The module's own work items (a child never lands in the general task module): what, until when, and "Kapat" with
// what was done. A suspension task closes only with the reinstate or exit decision. `inline` (the glass design, the supervisor's
// screen): the close form opens in the task's row instead of the window.
const props = defineProps<{ tasks: OrphanTask[]; canClose: boolean; showFile?: boolean; inline?: boolean }>();
const emit = defineEmits<{ closed: [task: OrphanTask] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const fmt = useFormat();
const monitoring = useOrphanMonitoring();
const closing = ref<OrphanTask | null>(null);
const outcome = ref<"done" | "cancelled">("done");
const note = ref("");
const tried = ref(false);
const busy = ref(false);

function open(task: OrphanTask) {
  closing.value = task;
  outcome.value = "done";
  note.value = "";
  tried.value = false;
}

async function save() {
  const task = closing.value;
  if (!task || busy.value) return;
  tried.value = true;
  if (noteError(note.value)) return;
  busy.value = true;
  try {
    const answer = await monitoring.closeTask(task.orphan_id, task.id, { status: outcome.value, note: note.value.trim() });
    toast.success(t("orphans.tasks.closed"));
    closing.value = null;
    emit("closed", answer);
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <div>
    <p v-if="!props.tasks.length" class="text-v2-body-sm text-v2-muted">{{ t("orphans.tasks.empty") }}</p>
    <ul v-else class="divide-y divide-v2-border rounded-v2-md border border-v2-border bg-v2-surface" data-testid="orphan-tasks">
      <li v-for="task in props.tasks" :key="task.id" class="flex flex-wrap items-center gap-v2-8 px-v2-12 py-v2-8" :data-task="task.id">
        <div class="min-w-0 flex-1">
          <p class="font-medium">
            <NuxtLink v-if="showFile" :to="`/orphans/${task.orphan_id}`" class="font-mono hover:underline">{{ task.file_number }}</NuxtLink>
            <template v-if="showFile"> · </template>{{ t(`orphans.tasks.kinds.${task.kind}`) }}
          </p>
          <p class="text-v2-body-sm text-v2-muted">
            <template v-if="task.due_on">{{ t("orphans.tasks.due", { date: fmt.date(task.due_on) }) }}</template>
            <template v-if="task.assigned_to"> · {{ task.assigned_to.name }}</template>
          </p>
          <p v-if="task.kind === 'suspension_decision'" class="text-v2-body-sm text-v2-muted">{{ t("orphans.tasks.byDecision") }}</p>
        </div>
        <UiStatusBadge v-if="task.overdue" family="problem" :label="t('orphans.tasks.overdue')" />
        <UiButton v-if="canClose && task.status === 'open' && task.kind !== 'suspension_decision' && !(inline && closing?.id === task.id)" size="sm" variant="outline" data-testid="task-close" @click="open(task)">
          {{ t("orphans.tasks.close") }}
        </UiButton>
        <OrphanTaskCloseForm v-if="inline && closing?.id === task.id" v-model:outcome="outcome" v-model:note="note" :tried="tried" class="w-full border-t border-v2-border pt-v2-12" @submit="save">
          <div class="flex flex-wrap justify-end gap-v2-8">
            <UiButton type="button" variant="outline" size="sm" @click="closing = null">{{ t("common.cancel") }}</UiButton>
            <UiButton type="submit" size="sm" :loading="busy" data-testid="task-close-save">{{ t("orphans.tasks.close") }}</UiButton>
          </div>
        </OrphanTaskCloseForm>
      </li>
    </ul>
    <UiModal :open="!inline && !!closing" size="sm" :title="t('orphans.tasks.closeTitle')" @close="closing = null">
      <OrphanTaskCloseForm v-if="closing" v-model:outcome="outcome" v-model:note="note" :tried="tried" @submit="save" />
      <template #footer>
        <UiButton variant="outline" @click="closing = null">{{ t("common.cancel") }}</UiButton>
        <UiButton :loading="busy" data-testid="task-close-save" @click="save">{{ t("orphans.tasks.close") }}</UiButton>
      </template>
    </UiModal>
  </div>
</template>
