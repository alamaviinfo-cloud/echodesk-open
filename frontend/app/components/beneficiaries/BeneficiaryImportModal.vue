<script setup lang="ts">
import { useId } from "vue";
import { AlertTriangle, CheckCircle2, Download, XCircle } from "lucide-vue-next";
import type { BeneficiaryImportPreview } from "~/types";

const props = defineProps<{
  open: boolean;
  charityId: string;
}>();

const emit = defineEmits<{ close: []; imported: [] }>();

const { t, te, locale } = useI18n();
const fmt = useFormat();
const api = useApi();
const toast = useToast();

const PREVIEW_LIMIT = 100;
const fileInputId = useId();
const base = computed(() => `/charities/${props.charityId}/beneficiaries/import`);
const parsing = ref(false);
const importing = ref(false);
const parseError = ref("");
const preview = ref<BeneficiaryImportPreview | null>(null);
// Rows matching an existing national ID are skipped unless the user opts in.
const skipDuplicates = ref(true);

watch(
  () => props.open,
  (open) => {
    if (!open) return;
    preview.value = null;
    parseError.value = "";
    skipDuplicates.value = true;
    parsing.value = false;
    importing.value = false;
  },
);

const rowsToImport = computed(() =>
  (preview.value?.rows ?? []).filter((r) => r.valid && !(skipDuplicates.value && r.duplicate)),
);
const previewRows = computed(() => preview.value?.rows.slice(0, PREVIEW_LIMIT) ?? []);
const isCapped = computed(() => (preview.value?.rows.length ?? 0) > PREVIEW_LIMIT);

async function onFile(e: Event) {
  const input = e.target as HTMLInputElement;
  const file = input.files?.[0];
  if (!file) return;
  parsing.value = true;
  preview.value = null;
  parseError.value = "";
  try {
    const fd = new FormData();
    fd.append("file", file);
    preview.value = await api.postFile<BeneficiaryImportPreview>(`${base.value}/preview`, fd);
  } catch (err) {
    // Network failures and unreadable files both land here.
    parseError.value = t("beneficiaries.importParseError");
    toast.error(api.resolveError(err));
  } finally {
    parsing.value = false;
    input.value = "";
  }
}

async function commit() {
  if (!rowsToImport.value.length || importing.value) return;
  importing.value = true;
  try {
    const res = await api.post<{ households_created: number; beneficiaries_created: number }>(`${base.value}/commit`, {
      rows: rowsToImport.value.map((r) => r.data),
    });
    toast.success(t("beneficiaries.imported", { n: res.beneficiaries_created, h: res.households_created }));
    preview.value = null;
    emit("imported");
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    importing.value = false;
  }
}

function rowErrors(errors: string[]): string {
  return errors.map((code) => (te(`beneficiaries.importError.${code}`) ? t(`beneficiaries.importError.${code}`) : code)).join(", ");
}

// Header names must match the backend's import aliases (api/beneficiaries/services.py
// HEADER_MAP), so they live here rather than in the translation files.
const TEMPLATE = {
  tr: {
    header: ["ad", "soyad", "cinsiyet", "doğum tarihi", "topluluk", "kimlik no", "telefon", "kırılganlık", "ilişki", "aile kodu", "hane reisi"],
    example: ["Ayşe", "Örnek", "female", "1985-04-12", "Merkez", "", "+90 555 000 00 01", "widow", "", "H1", "evet"],
  },
  en: {
    header: ["first name", "last name", "gender", "date of birth", "community", "national id", "phone", "vulnerability", "relation", "household code", "household head"],
    example: ["Sara", "Example", "female", "1985-04-12", "North camp", "", "+90 555 000 00 01", "widow", "", "H1", "yes"],
  },
} as const;

function downloadTemplate() {
  const tpl = locale.value === "tr" ? TEMPLATE.tr : TEMPLATE.en;
  const csv = `${tpl.header.join(",")}\n${tpl.example.join(",")}\n`;
  // BOM so Excel opens the Turkish characters correctly.
  const url = URL.createObjectURL(new Blob(["﻿", csv], { type: "text/csv;charset=utf-8" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = "beneficiaries-template.csv";
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
</script>

<template>
  <UiModal :open="open" :title="t('beneficiaries.importTitle')" size="lg" @close="emit('close')">
    <div class="space-y-4">
      <p class="text-sm text-muted-foreground">{{ t("beneficiaries.importHint") }}</p>
      <UiButton variant="outline" size="sm" type="button" data-testid="import-template" @click="downloadTemplate">
        <Download class="size-4" /> {{ t("beneficiaries.downloadTemplate") }}
      </UiButton>

      <div>
        <label :for="fileInputId" class="mb-1 block text-sm font-medium">{{ t("beneficiaries.importFileLabel") }}</label>
        <input
          :id="fileInputId"
          type="file"
          accept=".csv,.xlsx,.xlsm"
          class="block w-full text-sm"
          :disabled="parsing || importing"
          data-testid="import-file"
          @change="onFile"
        />
      </div>

      <UiSkeletonList v-if="parsing" variant="table" :rows="3" />

      <p v-else-if="parseError" class="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800" role="alert">
        {{ parseError }}
      </p>

      <div v-else-if="preview" class="space-y-3">
        <ul class="flex flex-wrap gap-3 text-sm">
          <li class="inline-flex items-center gap-1 text-emerald-800"><CheckCircle2 class="size-4" aria-hidden="true" /> {{ t("beneficiaries.valid") }}: {{ fmt.number(preview.valid_count) }}</li>
          <li class="inline-flex items-center gap-1 text-red-700"><XCircle class="size-4" aria-hidden="true" /> {{ t("beneficiaries.errors") }}: {{ fmt.number(preview.error_count) }}</li>
          <li class="inline-flex items-center gap-1 text-amber-800"><AlertTriangle class="size-4" aria-hidden="true" /> {{ t("beneficiaries.duplicates") }}: {{ fmt.number(preview.duplicate_count) }}</li>
        </ul>

        <label v-if="preview.duplicate_count" class="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
          <input v-model="skipDuplicates" type="checkbox" class="mt-0.5" data-testid="skip-duplicates" />
          <span>
            <span class="font-medium">{{ t("beneficiaries.skipDuplicates") }}</span>
            <span class="block text-xs">{{ t("beneficiaries.skipDuplicatesHint") }}</span>
          </span>
        </label>

        <p v-if="isCapped" class="text-xs text-muted-foreground" data-testid="preview-capped">
          {{ t("beneficiaries.previewCapped", { shown: PREVIEW_LIMIT, total: preview.rows.length }) }}
        </p>

        <div class="max-h-64 overflow-auto rounded-lg border text-xs">
          <table class="w-full">
            <thead class="sticky top-0 bg-slate-50">
              <tr>
                <th scope="col" class="px-2 py-1 text-left">{{ t("beneficiaries.importRow") }}</th>
                <th scope="col" class="px-2 py-1 text-left">{{ t("common.name") }}</th>
                <th scope="col" class="px-2 py-1 text-left">{{ t("beneficiaries.community") }}</th>
                <th scope="col" class="px-2 py-1 text-left">{{ t("beneficiaries.status") }}</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="r in previewRows"
                :key="r.row"
                class="border-t"
                :class="{ 'bg-red-50/60': !r.valid, 'bg-amber-50/60': r.valid && r.duplicate }"
              >
                <td class="px-2 py-1 tabular-nums">{{ r.row }}</td>
                <td class="px-2 py-1">{{ r.data.first_name }} {{ r.data.last_name }}</td>
                <td class="px-2 py-1">{{ r.data.community }}</td>
                <td class="px-2 py-1">
                  <span v-if="!r.valid" class="text-red-700">{{ rowErrors(r.errors) }}</span>
                  <span v-else-if="r.duplicate" class="text-amber-800">
                    {{ skipDuplicates ? t("beneficiaries.duplicateSkipped") : t("beneficiaries.duplicate") }}
                  </span>
                  <span v-else class="text-emerald-800">{{ t("beneficiaries.importRowOk") }}</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
    <template #footer>
      <UiButton variant="outline" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
      <UiButton :disabled="!rowsToImport.length" :loading="importing" data-testid="import-commit" @click="commit">
        {{ t("beneficiaries.importCommit", { n: rowsToImport.length }) }}
      </UiButton>
    </template>
  </UiModal>
</template>
