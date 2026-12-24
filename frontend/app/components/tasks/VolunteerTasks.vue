<script setup lang="ts">
import { CheckCircle2 } from "lucide-vue-next";
import type { MyTaskItem } from "~/types";

/** The tasks given to one volunteer, each a link to the task on its board. */
const props = defineProps<{ charityId: string; volunteerId: string }>();

const { t } = useI18n();
const api = useApi();

const tasks = ref<MyTaskItem[]>([]);
const loading = ref(true);
const failed = ref(false);

watch(() => props.volunteerId, load, { immediate: true });

async function load() {
  loading.value = true;
  failed.value = false;
  try {
    tasks.value = await api.get<MyTaskItem[]>(`/charities/${props.charityId}/tasks/by/volunteer/${props.volunteerId}`);
  } catch {
    failed.value = true;
  } finally {
    loading.value = false;
  }
}
</script>

<template>
  <UiSkeletonList v-if="loading" variant="list" :rows="3" />
  <UiErrorState v-else-if="failed" compact @retry="load" />
  <UiCard v-else class="p-5" data-testid="volunteer-tasks">
    <p class="font-semibold text-sm mb-3">{{ t("tasks.assignedTasks") }} <span class="text-slate-500">({{ tasks.length }})</span></p>
    <EmptyState v-if="!tasks.length" bare :title="t('tasks.noAssignedTasks')" class="!py-4" />
    <div v-else class="divide-y divide-slate-50">
      <NuxtLink
        v-for="task in tasks"
        :key="task.id"
        :to="`/tasks/board/${task.board_id}?task=${task.id}`"
        class="flex items-center gap-2.5 py-2 hover:bg-slate-50 -mx-2 px-2 rounded transition-colors"
      >
        <CheckCircle2 class="size-4 shrink-0" :class="task.is_completed ? 'text-emerald-600' : 'text-slate-400'" aria-hidden="true" />
        <span class="sr-only">{{ task.is_completed ? t("tasks.completed") : t("tasks.open") }}</span>
        <div class="flex-1 min-w-0">
          <p class="text-sm truncate" :class="task.is_completed ? 'line-through text-slate-500' : ''">{{ task.title }}</p>
          <p class="text-[11px] text-slate-500 truncate">{{ task.board_name }}</p>
        </div>
        <TaskDueChip :due-date="task.due_date" :completed="task.is_completed" />
      </NuxtLink>
    </div>
  </UiCard>
</template>
