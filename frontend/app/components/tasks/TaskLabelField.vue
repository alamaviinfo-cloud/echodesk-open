<script setup lang="ts">
import { Check, Plus, X } from "lucide-vue-next";
import type { TaskLabel } from "~/types";
import { labelColorClass } from "~/utils/taskUi";

// The task's labels plus an inline picker that can also create a new label.
const props = defineProps<{
  charityId: string;
  selected: TaskLabel[];
  available: TaskLabel[];
  canManage: boolean;
}>();

const emit = defineEmits<{ change: [labelIds: string[]]; created: [label: TaskLabel] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();

const open = ref(false);
const newName = ref("");
const creating = ref(false);
const LABEL_PALETTE = ["blue", "emerald", "amber", "rose", "violet", "teal", "orange"];

const localIds = ref<string[]>(props.selected.map((l) => l.id));
watch(
  () => props.selected.map((l) => l.id).join(","),
  () => {
    localIds.value = props.selected.map((l) => l.id);
  },
);

const selectedIds = computed(() => localIds.value);
const displayedSelected = computed(() => {
  const byId = new Map<string, TaskLabel>();
  for (const label of props.selected) byId.set(label.id, label);
  for (const label of props.available) byId.set(label.id, label);
  return localIds.value.map((id) => byId.get(id)).filter((l): l is TaskLabel => !!l);
});

function toggle(label: TaskLabel) {
  const ids = localIds.value;
  const next = ids.includes(label.id) ? ids.filter((id) => id !== label.id) : [...ids, label.id];
  localIds.value = next;
  emit("change", next);
}

async function create() {
  const name = newName.value.trim();
  if (!name || creating.value) return;
  creating.value = true;
  try {
    const label = await api.post<TaskLabel>(`/charities/${props.charityId}/task-labels`, {
      name,
      color: LABEL_PALETTE[props.available.length % LABEL_PALETTE.length],
    });
    newName.value = "";
    emit("created", label);
    const next = localIds.value.includes(label.id) ? localIds.value : [...localIds.value, label.id];
    localIds.value = next;
    emit("change", next);
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    creating.value = false;
  }
}
</script>

<template>
  <div>
    <div class="flex flex-wrap gap-1.5">
      <span
        v-for="label in displayedSelected"
        :key="label.id"
        class="inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[11px] font-medium"
        :class="labelColorClass(label.color)"
      >
        {{ label.name }}
        <button
          v-if="canManage"
          type="button"
          class="rounded opacity-70 hover:opacity-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          :aria-label="t('common.removeItem', { name: label.name })"
          @click="toggle(label)"
        >
          <X class="size-3" aria-hidden="true" />
        </button>
      </span>
      <button
        v-if="canManage"
        type="button"
        :aria-expanded="open"
        class="inline-flex items-center gap-1 rounded-md border border-dashed border-slate-300 px-2 py-0.5 text-[11px] text-slate-600 transition-colors hover:border-primary-400 hover:text-primary-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        @click="open = !open"
      >
        <Plus class="size-3" aria-hidden="true" /> {{ t("tasks.addLabel") }}
      </button>
    </div>
    <div v-if="open" class="mt-2 space-y-2 rounded-lg border border-slate-200 p-2">
      <div class="flex flex-wrap gap-1.5">
        <button
          v-for="label in available"
          :key="label.id"
          type="button"
          :aria-pressed="selectedIds.includes(label.id)"
          class="inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[11px] font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          :class="[labelColorClass(label.color), selectedIds.includes(label.id) ? 'ring-1 ring-current' : 'opacity-70 hover:opacity-100']"
          @click="toggle(label)"
        >
          <Check v-if="selectedIds.includes(label.id)" class="size-3" aria-hidden="true" />
          {{ label.name }}
        </button>
      </div>
      <form class="flex gap-1.5" @submit.prevent="create">
        <UiInput v-model="newName" :placeholder="t('tasks.newLabelPlaceholder')" :aria-label="t('tasks.newLabelPlaceholder')" class="h-8 text-xs" />
        <UiButton type="submit" size="sm" variant="outline" :loading="creating" :disabled="!newName.trim()">{{ t("common.add") }}</UiButton>
      </form>
    </div>
  </div>
</template>
