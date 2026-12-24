<script setup lang="ts">
import { AlertTriangle, CopyCheck, XCircle } from "lucide-vue-next";
import type { ImportOnDuplicate, ImportPreviewRow, ImportRowAction } from "~/types/volunteerImport";
import { displayValue, issueText, rowAction } from "~/utils/volunteerImport";

// One previewed sheet row: name + contact line, what the import will do with it, and why.
const props = defineProps<{ row: ImportPreviewRow; mode: ImportOnDuplicate }>();

const { t, te } = useI18n();
const ACTION_VARIANT: Record<ImportRowAction, "success" | "info" | "default" | "danger" | "primary"> = {
  create: "success", restore: "primary", update: "info", skip: "default", error: "danger",
};
const DETAIL_FIELDS = ["city", "status", "skills", "languages", "availability"];

const action = computed(() => rowAction(props.row, props.mode));
const name = computed(() => `${props.row.values.first_name ?? ""} ${props.row.values.last_name ?? ""}`.trim());
const contact = computed(() =>
  [props.row.values.email, props.row.values.phone].filter((v) => typeof v === "string" && v).join(" · "),
);
const details = computed(() =>
  DETAIL_FIELDS.map((field) => displayValue(field, props.row.values[field], t, te)).filter(Boolean).join(" · "),
);
const duplicateText = computed(() => {
  const dup = props.row.duplicate;
  if (!dup) return "";
  const by = dup.by.map((kind) => t(`volunteerImport.preview.by.${kind}`)).join(", ");
  if (dup.source === "file") return t("volunteerImport.preview.duplicateInFile", { row: dup.row ?? "?", by });
  return dup.volunteer
    ? t("volunteerImport.preview.duplicateOf", { name: dup.volunteer.name, code: dup.volunteer.code, by })
    : t("volunteerImport.preview.duplicateHidden", { by });
});
</script>

<template>
  <li class="px-3 py-2.5" :class="action === 'error' && 'bg-red-50/50'" :data-testid="`import-row-${row.row}`">
    <div class="flex items-start gap-2">
      <span class="w-9 shrink-0 pt-0.5 text-xs tabular-nums text-slate-500" :title="t('volunteerImport.preview.rowNumber')">
        {{ row.row }}
      </span>
      <div class="min-w-0 flex-1">
        <p class="truncate text-sm font-medium text-slate-900">{{ name || t("volunteerImport.preview.noName") }}</p>
        <p v-if="contact" class="truncate text-xs text-slate-600">{{ contact }}</p>
        <p v-if="details" class="truncate text-xs text-slate-500">{{ details }}</p>
        <p v-if="row.hidden.length" class="mt-0.5">
          <UiHiddenValue :label="t('volunteerImport.preview.sensitiveHidden')" />
        </p>
      </div>
      <UiBadge :variant="ACTION_VARIANT[action]" class="shrink-0" :data-testid="`import-row-action-${row.row}`">
        {{ t(`volunteerImport.preview.action.${action}`) }}
      </UiBadge>
    </div>
    <ul v-if="row.errors.length || row.warnings.length || duplicateText" class="ml-11 mt-1 space-y-0.5 text-xs">
      <li v-for="issue in row.errors" :key="`e-${issue.field}-${issue.code}`" class="flex items-start gap-1 text-red-700">
        <XCircle class="mt-px size-3.5 shrink-0" aria-hidden="true" />
        <span><span class="sr-only">{{ t("volunteerImport.preview.error") }}: </span>{{ issueText(issue, t, te) }}</span>
      </li>
      <li v-if="duplicateText" class="flex items-start gap-1 text-sky-800">
        <CopyCheck class="mt-px size-3.5 shrink-0" aria-hidden="true" /> <span>{{ duplicateText }}</span>
      </li>
      <li v-for="issue in row.warnings" :key="`w-${issue.field}-${issue.code}`" class="flex items-start gap-1 text-amber-800">
        <AlertTriangle class="mt-px size-3.5 shrink-0" aria-hidden="true" />
        <span><span class="sr-only">{{ t("volunteerImport.preview.warning") }}: </span>{{ issueText(issue, t, te) }}</span>
      </li>
    </ul>
  </li>
</template>
