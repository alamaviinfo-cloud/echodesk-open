<script setup lang="ts">
import { CheckSquare, X } from "lucide-vue-next";
import type { TaskSection } from "~/types";

// Actions for the tasks ticked in selection mode.
defineProps<{ count: number; sections: TaskSection[]; busy: boolean }>();

const emit = defineEmits<{ complete: []; move: [sectionId: string]; delete: []; clear: [] }>();
const { t } = useI18n();

function onMove(event: Event) {
  const select = event.target as HTMLSelectElement;
  if (select.value) emit("move", select.value);
  select.value = "";
}
</script>

<template>
  <div
    role="region"
    :aria-label="t('tasks.selectedCount', { n: count })"
    data-testid="bulk-bar"
    class="mb-4 flex flex-wrap items-center gap-2 rounded-xl border border-primary-200 bg-primary-50 px-3 py-2 text-sm"
  >
    <CheckSquare class="size-4 text-primary-600" aria-hidden="true" />
    <span class="font-medium text-primary-700" aria-live="polite">{{ t("tasks.selectedCount", { n: count }) }}</span>
    <span class="flex-1" />
    <UiButton size="sm" variant="outline" :disabled="busy" @click="emit('complete')">{{ t("tasks.bulkComplete") }}</UiButton>
    <select v-if="sections.length" class="ui-select ui-select-sm w-auto" :aria-label="t('tasks.bulkMove')" :disabled="busy" @change="onMove">
      <option value="">{{ t("tasks.bulkMove") }}</option>
      <option v-for="s in sections" :key="s.id" :value="s.id">{{ s.name }}</option>
    </select>
    <UiButton size="sm" variant="outline" class="text-rose-700" :disabled="busy" @click="emit('delete')">{{ t("common.delete") }}</UiButton>
    <UiIconButton size="sm" :label="t('tasks.clearSelection')" @click="emit('clear')">
      <X class="size-4" />
    </UiIconButton>
  </div>
</template>
