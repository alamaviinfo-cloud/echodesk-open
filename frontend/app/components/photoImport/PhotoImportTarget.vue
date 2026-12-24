<script setup lang="ts">
import { computed, ref, watch } from "vue";
import type { AssessmentRound } from "~/types/assessments";
import type { PhotoImportDocType, PhotoImportMode, PhotoImportOrphanRef } from "~/types/photoImport";
import { useAssessmentsApi } from "~/composables/useAssessmentsApi";
import { DOC_TYPE_FIELDS, DOC_TYPES } from "~/utils/photoImport";
import PhotoImportOrphanPicker from "~/components/photoImport/PhotoImportOrphanPicker.vue";

type ChosenOrphan = PhotoImportOrphanRef & { name: string };

/**
 * Where the read values go, chosen before sending: the assessment round of a paper form; the file and the document
 * type of a document (only the fields that type needs are asked for). A list needs nothing: its rows become files.
 */
const props = defineProps<{ mode: PhotoImportMode; roundId: string; orphan: ChosenOrphan | null; docType: PhotoImportDocType | ""; disabled?: boolean }>();
const emit = defineEmits<{ "update:roundId": [id: string]; "update:orphan": [orphan: ChosenOrphan | null]; "update:docType": [type: PhotoImportDocType | ""] }>();
const { t } = useI18n();
const assessments = useAssessmentsApi();

const rounds = ref<AssessmentRound[]>([]);
const roundsError = ref("");
watch(() => props.mode, async (mode) => {
  if (mode !== "form" || rounds.value.length) return;
  try {
    rounds.value = (await assessments.rounds()).filter((round) => round.status !== "closed");
    roundsError.value = "";
  } catch (err) {
    roundsError.value = assessments.resolveError(err);
  }
}, { immediate: true });

const roundOptions = computed(() => rounds.value.map((round) => ({ value: round.id, label: `${round.code_prefix} · ${round.name}` })));
const docOptions = computed(() => DOC_TYPES.map((type) => ({ value: type, label: t(`orphans.docTypes.${type}`) })));
const reads = computed(() => (props.docType ? DOC_TYPE_FIELDS[props.docType].map((key) => t(`photoImport.fields.${key}`)).join(", ") : ""));
</script>

<template>
  <div v-if="mode === 'form'" class="max-w-md" data-testid="photo-import-target-form">
    <UiFormField :label="t('photoImport.upload.round')" required :hint="t('photoImport.upload.roundHint')" :error="roundsError || undefined">
      <UiSelect :model-value="roundId" :options="roundOptions" :placeholder="t('photoImport.upload.choose')" :disabled="disabled" data-testid="photo-import-round" @update:model-value="emit('update:roundId', $event)" />
    </UiFormField>
  </div>
  <div v-else-if="mode === 'document'" class="grid gap-v2-12 md:grid-cols-2" data-testid="photo-import-target-document">
    <UiFormField :label="t('photoImport.upload.orphan')" required :hint="t('photoImport.upload.orphanHint')">
      <PhotoImportOrphanPicker :model-value="orphan" :disabled="disabled" @update:model-value="emit('update:orphan', $event)" />
    </UiFormField>
    <UiFormField :label="t('photoImport.upload.docType')" required :hint="reads ? t('photoImport.upload.reads', { fields: reads }) : undefined">
      <UiSelect :model-value="docType" :options="docOptions" :placeholder="t('photoImport.upload.choose')" :disabled="disabled" data-testid="photo-import-doc-type" @update:model-value="emit('update:docType', $event as PhotoImportDocType)" />
    </UiFormField>
  </div>
  <p v-else class="text-v2-body-sm text-v2-muted" data-testid="photo-import-target-list">{{ t("photoImport.upload.listHint") }}</p>
</template>
