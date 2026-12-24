<script setup lang="ts">
import { nextTick, ref, watch } from "vue";
import type { CharityFile } from "~/types";
import type { RecordPanel } from "~/composables/useRecordPanel";
import FileCamRow from "./FileCamRow.vue";

/** The files flat on the sheet, one row each; FileList keeps the state (selection, panel, delete). */
const props = defineProps<{
  panel: RecordPanel;
  files: CharityFile[];
  selected: string[];
  allSelected: boolean;
  busy: boolean;
  selectable?: boolean;
}>();

const emit = defineEmits<{ toggle: [id: string]; toggleAll: [] }>();

const { t } = useI18n();
const root = ref<HTMLElement | null>(null);

// When the panel closes, focus goes back to the row that was open last (stepping moved it), not to the page top.
let lastOpen = "";
watch(() => props.panel.id.value, (id, before) => {
  if (id) lastOpen = id;
  else if (before && lastOpen) {
    const target = lastOpen;
    lastOpen = "";
    void nextTick(() => root.value?.querySelector<HTMLElement>(`[data-row-key="${target}"] a`)?.focus());
  }
});
</script>

<template>
  <div ref="root" data-testid="file-cam-list" :aria-busy="busy || undefined" class="transition-opacity duration-150" :class="busy ? 'opacity-60' : ''">
    <label v-if="selectable" class="mb-v2-4 inline-flex min-h-11 items-center gap-v2-8 px-v2-8 text-v2-body-sm text-v2-muted">
      <input type="checkbox" data-testid="select-all" class="size-4 accent-v2-brand" :checked="allSelected" @change="emit('toggleAll')" />
      {{ t("files.selectAll") }}
    </label>
    <ul class="divide-y divide-v2-border">
      <FileCamRow
        v-for="file in files"
        :key="file.id"
        :file="file"
        :panel="panel"
        :selectable="selectable"
        :selected="selected.includes(file.id)"
        @toggle="emit('toggle', file.id)"
      />
    </ul>
  </div>
</template>
