<script setup lang="ts">
import { computed, useId } from "vue";
import { Trash2 } from "lucide-vue-next";
import UiDrawer from "~/components/ui/Drawer.vue";
import { usePanelRecord } from "~/composables/usePanelRecord";
import type { RecordPanel } from "~/composables/useRecordPanel";
import type { CharityFile, FileFolder } from "~/types";
import type { FileUpdateBody } from "~/composables/useFileSave";
import FileEditForm from "./FileEditForm.vue";
import FilePanelFacts from "./FilePanelFacts.vue";

/**
 * One file beside the list (`?item=<id>`, up and down through the rows loaded). There is no single-file endpoint, so
 * the panel shows only a row of the list read in its own organization (`loadedFor`); a deep link to a file outside this
 * list says so.
 */
const props = defineProps<{
  panel: RecordPanel;
  charityId: string;
  files: CharityFile[];
  ready: boolean;
  loadedFor: string;
  folders?: FileFolder[];
  canEdit: boolean;
  canDelete: boolean;
  /** The list's save (`useFileSave`): it outlives this body, which unmounts on a step or close. */
  save: (file: CharityFile, body: FileUpdateBody, moved: boolean) => Promise<CharityFile | null>;
  savingId: string | null;
  deletingId: string | null;
}>();

const emit = defineEmits<{ delete: [file: CharityFile] }>();

const { t } = useI18n();
const charity = useCharity();
const formId = useId();

const find = (id: string) => props.files.find((f) => f.id === id) ?? null;
const open = usePanelRecord<CharityFile>(props.panel, {
  // Only a list that belongs to the organization now open; a switch waits for the new list.
  enabled: () => props.ready && props.loadedFor !== "" && props.loadedFor === (charity.current.value?.id ?? ""),
  listed: find,
  load: async (id) => {
    const found = find(id);
    if (!found) throw new Error("files.cam.notInList");
    return found;
  },
});
// Facts follow the list's own copy (fresh links); the form keeps the copy it opened with until saved.
const file = computed(() => (open.record.value ? find(open.record.value.id) : null));
const gone = computed(() => open.state.value === "error" || (open.state.value === "ready" && !file.value));
const title = computed(() => file.value?.name ?? t("files.cam.fileDetails"));

async function submit(body: FileUpdateBody, moved: boolean) {
  const editing = open.record.value;
  if (!editing) return;
  const updated = await props.save(editing, body, moved);
  // `sync` only touches the panel while that same file is still open.
  if (updated) open.sync(updated, (f) => f.id);
}
</script>

<template>
  <UiDrawer :open="panel.isOpen.value" :title="title" width-class="sm:w-[480px]" :panel="panel" @close="panel.close()">
    <div class="custom-scrollbar flex-1 space-y-v2-24 overflow-y-auto overscroll-contain px-v2-24 py-v2-16" data-testid="file-panel">
      <p v-if="gone" class="text-v2-body text-v2-muted" data-testid="file-panel-gone">{{ t("files.cam.notInList") }}</p>
      <template v-else-if="file && open.record.value">
        <FilePanelFacts :file="file" />
        <section v-if="canEdit" :aria-label="t('files.editFile')" class="space-y-v2-12">
          <h3 class="text-v2-body font-v2-strong text-v2-strong">{{ t("files.editFile") }}</h3>
          <FileEditForm
            :charity-id="charityId"
            :file="open.record.value"
            :form-id="formId"
            :folders="folders"
            @submit="submit"
          />
        </section>
      </template>
      <UiSkeletonList v-else variant="list" :rows="3" />
    </div>
    <!-- The foot is its own root in the drawer: a viewer without an action gets no empty strip. -->
    <div v-if="file && !gone && (canEdit || canDelete)" class="cam-panel-foot" data-testid="file-panel-foot">
      <UiButton v-if="canDelete" variant="outline" :loading="deletingId === file.id" :disabled="!!deletingId" data-testid="file-panel-delete" @click="emit('delete', file)">
        <Trash2 class="size-4" aria-hidden="true" /> {{ t("common.delete") }}
      </UiButton>
      <UiButton v-if="canEdit" type="submit" :form="formId" :loading="savingId === file.id" :disabled="!!savingId && savingId !== file.id" data-testid="file-panel-save">{{ t("common.save") }}</UiButton>
    </div>
  </UiDrawer>
</template>
