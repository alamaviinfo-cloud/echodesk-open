<script setup lang="ts">
import { Download, FileSpreadsheet, ShieldCheck } from "lucide-vue-next";
import { IMPORT_ACCEPT, IMPORT_MAX_MB } from "~/utils/volunteerImport";

defineProps<{ busy: boolean; error: string }>();
const emit = defineEmits<{ choose: [file: File | null]; template: [] }>();

const { t } = useI18n();
const picked = ref<File | null>(null);
const pickError = ref("");

function onPick(file: File | null) {
  picked.value = file;
  pickError.value = "";
  emit("choose", file);
}

function onPickError(code: string) {
  pickError.value = t(code === "file_too_large" ? "volunteerImport.upload.tooLarge" : "volunteerImport.upload.wrongType", { n: IMPORT_MAX_MB });
}
</script>

<template>
  <div class="space-y-4" data-testid="import-upload">
    <p class="text-sm text-slate-600">{{ t("volunteerImport.upload.intro") }}</p>

    <UiFileUpload
      :model-value="picked"
      :accept="IMPORT_ACCEPT"
      :max-size-mb="IMPORT_MAX_MB"
      :disabled="busy"
      :placeholder="t('volunteerImport.upload.placeholder')"
      data-testid="import-file"
      @update:model-value="onPick"
      @error="onPickError"
    />

    <div v-if="busy" class="flex items-center gap-2 text-sm text-slate-600" aria-live="polite">
      <UiSpinner class="size-4" /> {{ t("volunteerImport.upload.reading") }}
    </div>
    <p
      v-else-if="pickError || error"
      class="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800"
      role="alert"
      data-testid="import-upload-error"
    >
      {{ pickError || error }}
    </p>

    <div class="flex flex-col gap-3 rounded-xl border border-slate-200 bg-slate-50 p-3 text-sm sm:flex-row sm:items-center">
      <FileSpreadsheet class="hidden size-5 shrink-0 text-emerald-700 sm:block" aria-hidden="true" />
      <p class="flex-1 text-slate-700">{{ t("volunteerImport.upload.templateHint") }}</p>
      <UiButton variant="outline" size="sm" type="button" data-testid="import-template" @click="emit('template')">
        <Download class="size-4" /> {{ t("volunteerImport.upload.template") }}
      </UiButton>
    </div>

    <ul class="space-y-1 text-xs text-muted-foreground">
      <li>{{ t("volunteerImport.upload.formats", { n: IMPORT_MAX_MB }) }}</li>
      <li class="flex items-start gap-1">
        <ShieldCheck class="mt-0.5 size-3.5 shrink-0" aria-hidden="true" /> {{ t("volunteerImport.upload.privacy") }}
      </li>
    </ul>
  </div>
</template>
