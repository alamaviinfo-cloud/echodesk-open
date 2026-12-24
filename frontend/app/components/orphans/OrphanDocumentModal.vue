<script setup lang="ts">
import { ref, watch } from "vue";
import type { DocumentInput, OrphanDocument } from "~/types/orphans";
import { useOrphans } from "~/composables/useOrphans";
import { isRetryableUpload } from "~/utils/uploadErrors";

// One document of the checklist: whether it is there, its dates, verified or not, a note — and the file itself
// (PDF or image ≤ 10 MB, checked for viruses on the way in, kept on the private storage). A new file replaces the old.
const props = defineProps<{ orphanId: string; document: OrphanDocument | null }>();
const emit = defineEmits<{ saved: [docs: OrphanDocument[]]; close: [] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const dialog = useConfirm();
const orphans = useOrphans();
const form = ref<Required<DocumentInput>>({ present: false, issued_on: null, valid_until: null, verified: false, note: "" });
const file = ref<File | null>(null);
const busy = ref(false);
const progress = ref(0);

watch(() => props.document, (d) => {
  file.value = null;
  if (d) form.value = { present: d.present, issued_on: d.issued_on, valid_until: d.valid_until, verified: d.verified, note: d.note };
}, { immediate: true });

const dateOrNull = (value: string) => value || null;

async function save() {
  const d = props.document;
  if (!d || busy.value) return;
  busy.value = true;
  let kept: OrphanDocument[] | null = null;
  try {
    kept = await orphans.updateDocument(props.orphanId, d.doc_type, { ...form.value, present: form.value.present || !!file.value, note: form.value.note.trim() });
    if (file.value) kept = await orphans.uploadDocument(props.orphanId, d.doc_type, file.value, (f) => (progress.value = f));
    emit("saved", kept);
    emit("close");
    toast.success(t("orphans.edit.saved"));
  } catch (err) {
    // The details were kept although the file failed: the checklist shows them, the window stays for a retry.
    if (kept) emit("saved", kept);
    toast.error(isRetryableUpload(err) ? t("orphans.documents.uploadRetry") : api.resolveError(err));
  } finally {
    busy.value = false;
    progress.value = 0;
  }
}

async function removeFile() {
  const d = props.document;
  if (!d || !(await dialog.confirm({ message: t("orphans.documents.removeFileConfirm"), danger: true, confirmText: t("common.delete") }))) return;
  busy.value = true;
  try {
    emit("saved", await orphans.removeDocumentFile(props.orphanId, d.doc_type));
    emit("close");
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <UiModal :open="!!document" size="md" :title="document ? t(`orphans.docTypes.${document.doc_type}`) : ''" @close="emit('close')">
    <form v-if="document" class="space-y-v2-12" data-testid="orphan-document-form" @submit.prevent="save">
      <label class="flex min-h-10 items-center gap-v2-8 text-v2-body-sm">
        <input v-model="form.present" type="checkbox" class="size-4" data-testid="doc-present" /> {{ t("orphans.documents.present") }}
      </label>
      <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2">
        <UiFormField :label="t('orphans.documents.issuedOn')">
          <UiInput type="date" :model-value="form.issued_on ?? ''" @update:model-value="form.issued_on = dateOrNull($event)" />
        </UiFormField>
        <UiFormField :label="t('orphans.documents.validUntilLabel')" :hint="t('orphans.documents.validHint')">
          <UiInput type="date" :model-value="form.valid_until ?? ''" @update:model-value="form.valid_until = dateOrNull($event)" />
        </UiFormField>
      </div>
      <label class="flex min-h-10 items-center gap-v2-8 text-v2-body-sm">
        <input v-model="form.verified" type="checkbox" class="size-4" data-testid="doc-verified" /> {{ t("orphans.documents.verifiedCheck") }}
      </label>
      <UiFormField :label="t('orphans.documents.note')">
        <UiInput v-model="form.note" maxlength="500" />
      </UiFormField>
      <UiFormField :label="document.has_file ? t('orphans.documents.replaceFile') : t('orphans.documents.file')" :hint="t('orphans.documents.fileHint')">
        <UiFileUpload v-model="file" accept="application/pdf,image/*" :max-size-mb="10" :busy="busy && !!file" data-testid="doc-file" />
      </UiFormField>
      <p v-if="busy && file && progress" class="text-v2-caption text-v2-muted">{{ Math.round(progress * 100) }}%</p>
      <UiButton v-if="document.has_file" variant="ghost" size="sm" :disabled="busy" data-testid="doc-remove-file" @click="removeFile">{{ t("orphans.documents.removeFile") }}</UiButton>
    </form>
    <template #footer>
      <UiButton variant="outline" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
      <UiButton :loading="busy" data-testid="doc-save" @click="save">{{ t("common.save") }}</UiButton>
    </template>
  </UiModal>
</template>
