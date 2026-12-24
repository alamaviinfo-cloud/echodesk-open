<script setup lang="ts">
import { Database, Download, FileText } from "lucide-vue-next";
import type { ApplicationAnswer, ApplicationFile } from "~/types/applications";
import { choiceLabel } from "~/utils/apply";
import PrivateFileLink from "~/components/uploads/PrivateFileLink.vue";

// What the applicant wrote. Withheld answers (no *.view_sensitive) show a lock; sensitive values that
// went onto the record (privacy: kept only there) are read from the record and marked "on the record".
const props = defineProps<{
  answers: ApplicationAnswer[];
  files: ApplicationFile[];
  /** The application's files read again: their per-viewer links expire (the shared upload pipeline). */
  refreshFiles?: () => Promise<ApplicationFile[]>;
}>();
const { t } = useI18n();
const fmt = useFormat();

function freshLinkOf(file: ApplicationFile): (() => Promise<string | null>) | undefined {
  const reload = props.refreshFiles;
  if (!reload || !file.file_id) return undefined;
  return async () => (await reload()).find((f) => f.file_id === file.file_id)?.download_url || null;
}

function filesOf(fieldId: string): ApplicationFile[] {
  return props.files.filter((f) => f.field_id === fieldId);
}

function display(a: ApplicationAnswer): string {
  const value = a.value;
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "boolean") return value ? t("apply.yes") : t("apply.no");
  if (a.field_type === "date" && typeof value === "string") return fmt.date(value);
  if (Array.isArray(value)) return value.map((v) => (typeof v === "string" ? choiceLabel(a, v, t) : v.name)).join(", ") || "—";
  if (a.field_type === "select" && typeof value === "string") return choiceLabel(a, value, t);
  return String(value);
}
</script>

<template>
  <dl class="divide-y divide-border rounded-xl border border-border bg-card" data-testid="application-answers">
    <div v-for="a in answers" :key="a.field_id" class="grid gap-1 px-4 py-3 sm:grid-cols-[minmax(0,14rem)_1fr] sm:gap-4">
      <dt class="text-sm font-medium text-slate-600">{{ a.label }}</dt>
      <dd class="min-w-0 text-sm text-foreground">
        <UiHiddenValue v-if="a.hidden" />
        <span v-else-if="a.on_record && (a.value === null || a.value === '')" class="inline-flex items-center gap-1 text-slate-600"><Database class="size-3.5" aria-hidden="true" /> {{ t("applications.detail.onRecord") }}</span>
        <ul v-else-if="a.field_type === 'file'" class="space-y-1">
          <li v-for="file in filesOf(a.field_id)" :key="file.file_id ?? file.name" class="flex items-center gap-2">
            <FileText class="size-4 shrink-0 text-slate-500" aria-hidden="true" />
            <PrivateFileLink v-if="file.download_url" :href="file.download_url" :refresh="freshLinkOf(file)" class="inline-flex min-w-0 items-center gap-1 truncate font-medium text-primary-700 underline-offset-2 hover:underline">
              {{ file.name }} <Download class="size-3.5 shrink-0" aria-hidden="true" />
            </PrivateFileLink>
            <UiHiddenValue v-else-if="file.hidden" />
            <span v-else class="text-slate-500">{{ file.name || t("applications.detail.fileGone") }}</span>
          </li>
          <li v-if="!filesOf(a.field_id).length" class="text-slate-500">—</li>
        </ul>
        <span v-else class="whitespace-pre-line break-words">
          {{ display(a) }}
          <span v-if="a.on_record" class="ml-1 inline-flex items-center gap-0.5 text-xs text-slate-500" :title="t('applications.detail.fromRecordHint')">
            <Database class="size-3" aria-hidden="true" /> {{ t("applications.detail.fromRecord") }}
          </span>
        </span>
      </dd>
    </div>
  </dl>
</template>
