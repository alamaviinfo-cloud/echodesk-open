<script setup lang="ts">
import { computed, ref } from "vue";
import { Plus } from "lucide-vue-next";
import type { PhotoImportDraft, PhotoImportField, PhotoImportGroupKind } from "~/types/photoImport";
import type { usePhotoImportReview } from "~/composables/usePhotoImportReview";
import { MAX_LIST_ROWS } from "~/utils/photoImport";
import PhotoImportPageViewer from "~/components/photoImport/PhotoImportPageViewer.vue";
import PhotoImportGroupCard from "~/components/photoImport/PhotoImportGroupCard.vue";
import PhotoImportDraftNotes from "~/components/photoImport/PhotoImportDraftNotes.vue";
import PhotoImportCamViewerFold from "~/components/photoImport/cam/PhotoImportCamViewerFold.vue";
import OrphanImportOptions from "~/components/orphans/OrphanImportOptions.vue";

/**
 * A ready draft's working area: its notes, the photographed page beside the read groups (the selected field's region
 * framed), adding a row or member, and the duplicate choice of a list. The selection lives here, so it goes with the
 * draft (the page drops the draft on a charity or draft switch). Page links expire: an image that no longer loads
 * reads the draft again, at most twice a minute.
 */
const props = defineProps<{ draft: PhotoImportDraft; review: ReturnType<typeof usePhotoImportReview>; duplicateMode: "skip" | "create" }>();
const emit = defineEmits<{ "update:duplicateMode": [mode: "skip" | "create"] }>();
const { t } = useI18n();
const { groups, busy } = props.review;

const selected = ref<{ groupId: string; field: PhotoImportField } | null>(null);
const selectedKey = computed(() => (selected.value ? `${selected.value.groupId}:${selected.value.field.key}` : null));
const focus = computed(() => (selected.value ? { page: selected.value.field.page, box: selected.value.field.box } : null));
const select = (groupId: string, field: PhotoImportField) => (selected.value = { groupId, field });

const numbers = computed(() => {
  const counts: Partial<Record<PhotoImportGroupKind, number>> = {};
  return Object.fromEntries(groups.value.map((group) => [group.id, (counts[group.kind] = (counts[group.kind] ?? 0) + 1)]));
});
const schemaOf = (kind: PhotoImportGroupKind) => props.draft.schema[kind] ?? [];
const addable = computed<PhotoImportGroupKind | null>(() => {
  if (props.draft.mode === "list") return groups.value.length < MAX_LIST_ROWS ? "child" : null;
  return props.draft.mode === "form" ? "member" : null;
});
const docTypeLabel = computed(() => (props.draft.doc_type ? t(`orphans.docTypes.${props.draft.doc_type}`) : ""));
const duplicates = computed(() => groups.value.filter((group) => group.validation.duplicate).length);

let imageReloadAt = 0;
function pageExpired() {
  if (Date.now() - imageReloadAt < 30_000) return;
  imageReloadAt = Date.now();
  void props.review.load(true);
}
</script>

<template>
  <PhotoImportDraftNotes :draft="draft" />
  <div class="grid gap-v2-16 lg:grid-cols-2">
    <div class="self-start lg:sticky lg:top-v2-16">
      <PhotoImportCamViewerFold>
        <PhotoImportPageViewer :key="draft.id" :pages="draft.pages" :focus="focus" @expired="pageExpired" />
      </PhotoImportCamViewerFold>
    </div>
    <div class="space-y-v2-12">
      <PhotoImportGroupCard
        v-for="group in groups"
        :key="group.id"
        :mode="draft.mode"
        :group="group"
        :number="numbers[group.id] ?? 1"
        :numbers="numbers"
        :schema="schemaOf(group.kind)"
        :doc-type-label="docTypeLabel"
        :selected-key="selectedKey"
        :disabled="!!busy"
        @select="select(group.id, $event)"
        @set="(key, value) => review.setValue(group.id, key, value)"
        @confirm="review.confirm(group.id, $event)"
        @clear="review.clear(group.id, $event)"
        @add-field="review.addField(group.id, $event)"
        @remove-field="review.removeField(group.id, $event)"
        @remove="review.removeGroup(group.id)"
      />
      <UiButton v-if="addable" variant="outline" size="sm" :disabled="!!busy" data-testid="photo-import-add-group" @click="review.addGroup(addable)">
        <Plus class="size-4" aria-hidden="true" /> {{ t(`photoImport.review.add.${addable}`) }}
      </UiButton>
      <p v-if="draft.mode === 'list' && !addable" class="text-v2-caption text-v2-muted">{{ t("photoImport.review.rowLimit", { n: MAX_LIST_ROWS }) }}</p>
    </div>
  </div>
  <OrphanImportOptions
    v-if="draft.mode === 'list' && duplicates"
    :model-value="duplicateMode"
    :duplicates="duplicates"
    :disabled="!!busy"
    @update:model-value="emit('update:duplicateMode', $event)"
  />
</template>
