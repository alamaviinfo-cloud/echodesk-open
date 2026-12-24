<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { ChevronDown } from "lucide-vue-next";
import type { FileFolder } from "~/types";
import { useMediaQuery } from "~/composables/useMediaQuery";
import { mediaBelow } from "~/utils/breakpoints";

/**
 * Where the folder tree sits. From `lg` the sheet's left column, parted from the list by space alone; below it a
 * disclosure on top of the list whose summary names the folder shown (the same tree inside, so its actions stay).
 */
const props = defineProps<{ folders: FileFolder[]; selectedId: string | null }>();

const { t } = useI18n();
const narrow = useMediaQuery(mediaBelow("lg"));
const expanded = ref(false);

function nameOf(list: FileFolder[], id: string): string | null {
  for (const folder of list) {
    if (folder.id === id) return folder.name;
    const inner = nameOf(folder.children ?? [], id);
    if (inner) return inner;
  }
  return null;
}
const current = computed(() => (props.selectedId ? nameOf(props.folders, props.selectedId) : null) ?? t("files.allFiles"));

// Picking a folder on a phone shows its files: the disclosure folds away.
watch(() => props.selectedId, () => (expanded.value = false));
</script>

<template>
  <details
    v-if="narrow"
    :open="expanded"
    class="rounded-v2-md bg-v2-subtle"
    data-testid="files-tree-disclosure"
    @toggle="expanded = ($event.target as HTMLDetailsElement).open"
  >
    <summary class="flex min-h-11 cursor-pointer list-none items-center gap-v2-8 px-v2-12 text-v2-body text-v2-text">
      <span class="text-v2-muted">{{ t("files.cam.folderShown") }}</span>
      <span class="min-w-0 flex-1 truncate font-v2-strong text-v2-strong" data-testid="files-tree-current">{{ current }}</span>
      <ChevronDown class="size-4 shrink-0 text-v2-muted" aria-hidden="true" />
    </summary>
    <div class="px-v2-8 pb-v2-8"><slot /></div>
  </details>
  <aside v-else class="w-60 shrink-0" data-testid="files-tree-column"><slot /></aside>
</template>
