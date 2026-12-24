<script setup lang="ts">
import { ref } from "vue";
import { Download, FileSpreadsheet, Lock, ShieldCheck } from "lucide-vue-next";
import { ORPHAN_IMPORT_ACCEPT, ORPHAN_IMPORT_MAX_MB } from "~/utils/orphanImport";

// Step one: the template and the file. The file is read by the server and kept only in this page's memory. Someone
// without `orphans.identity` is told up front that identity columns are not theirs to import.
withDefaults(defineProps<{ file: File | null; busy: boolean; error: string; identity?: boolean }>(), { identity: true });
const emit = defineEmits<{ choose: [file: File | null]; template: [] }>();

const { t } = useI18n();
const pickError = ref("");

function onPick(file: File | null) {
  pickError.value = "";
  emit("choose", file);
}

function onPickError(code: string) {
  pickError.value = t(code === "file_too_large" ? "orphans.import.upload.tooLarge" : "orphans.import.upload.wrongType", { n: ORPHAN_IMPORT_MAX_MB });
}
</script>

<template>
  <div class="space-y-v2-12" data-testid="orphan-import-upload">
    <div class="flex flex-col gap-v2-12 rounded-v2-md border border-v2-border bg-v2-subtle p-v2-12 sm:flex-row sm:items-center">
      <FileSpreadsheet class="hidden size-5 shrink-0 text-v2-muted sm:block" aria-hidden="true" />
      <p class="flex-1 text-v2-body-sm text-v2-text">{{ t("orphans.import.upload.templateHint") }}</p>
      <UiButton variant="outline" size="sm" type="button" data-testid="import-template" @click="emit('template')">
        <Download class="size-4" aria-hidden="true" /> {{ t("orphans.import.upload.template") }}
      </UiButton>
    </div>

    <UiFileUpload
      :model-value="file"
      :accept="ORPHAN_IMPORT_ACCEPT"
      :max-size-mb="ORPHAN_IMPORT_MAX_MB"
      :disabled="busy"
      :placeholder="t('orphans.import.upload.placeholder')"
      data-testid="import-file"
      @update:model-value="onPick"
      @error="onPickError"
    />

    <p v-if="busy" class="flex items-center gap-v2-8 text-v2-body-sm text-v2-muted" aria-live="polite" data-testid="import-reading">
      <UiSpinner class="size-4" /> {{ t("orphans.import.upload.reading") }}
    </p>
    <p
      v-else-if="pickError || error"
      class="rounded-v2-md border border-v2-problem-border bg-v2-problem-surface px-v2-12 py-v2-8 text-v2-body-sm text-v2-problem"
      role="alert"
      data-testid="import-upload-error"
    >
      {{ pickError || error }}
    </p>

    <ul class="space-y-v2-4 text-v2-caption text-v2-muted">
      <li>{{ t("orphans.import.upload.formats", { n: ORPHAN_IMPORT_MAX_MB }) }}</li>
      <li v-if="!identity" class="flex items-start gap-v2-4" data-testid="import-identity-note">
        <Lock class="mt-0.5 size-3.5 shrink-0" aria-hidden="true" /> {{ t("orphans.import.upload.identityNeedsPermission") }}
      </li>
      <li class="flex items-start gap-v2-4">
        <ShieldCheck class="mt-0.5 size-3.5 shrink-0" aria-hidden="true" /> {{ t("orphans.import.upload.privacy") }}
      </li>
    </ul>
  </div>
</template>
