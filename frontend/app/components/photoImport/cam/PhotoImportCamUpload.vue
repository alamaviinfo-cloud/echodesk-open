<script setup lang="ts">
import type { PhotoImportDraftSummary, PhotoImportMode, PhotoImportStatus } from "~/types/photoImport";
import PhotoImportUpload from "~/components/photoImport/PhotoImportUpload.vue";

/**
 * Glass `/orphans/photo-import`: the upload folded above the list, opened
 * and closed by the header's "Upload photos". Folding only hides it (`v-show`): a send that is still out keeps its
 * form, its step-up and its answer, and the picked pages stay until they are sent or the organization changes.
 */
defineProps<{ open: boolean; status: PhotoImportStatus; initialMode?: PhotoImportMode | null }>();
const emit = defineEmits<{ uploaded: [drafts: PhotoImportDraftSummary[]] }>();
const { t } = useI18n();
</script>

<template>
  <UiSection v-show="open" id="photo-import-upload-area" class="cam-rise" :title="t('photoImport.upload.title')" :description="t('photoImport.upload.description')" flush>
    <PhotoImportUpload :status="status" :initial-mode="initialMode" @uploaded="emit('uploaded', $event)" />
  </UiSection>
</template>
