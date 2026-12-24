<script setup lang="ts">
import { computed } from "vue";
import { Home, Lock } from "lucide-vue-next";
import type { ImportPreviewRow } from "~/types/orphans";
import type { StatusFamily } from "~/utils/status";
import { duplicateText, fieldLabel, issueText, rowFacts, rowName, valueText } from "~/utils/orphanImport";

// One row of the preview: its number and name, ready / error / duplicate, the problems in words, and the cleaned
// values (identity values are never sent back: only that they were there).
const props = defineProps<{ row: ImportPreviewRow; fieldOrder: readonly string[] }>();

const { t, te } = useI18n();
const fmt = useFormat();
const badge = computed<{ family: StatusFamily; label: string }>(() => {
  if (props.row.errors.length) return { family: "problem", label: t("orphans.import.rowState.error") };
  if (props.row.duplicate) return { family: "waiting", label: t("orphans.import.rowState.duplicate") };
  if (props.row.action === "update") return { family: "done", label: t("orphans.import.rowState.update") };
  if (props.row.action === "unchanged") return { family: "closed", label: t("orphans.import.rowState.unchanged") };
  return { family: "done", label: t("orphans.import.rowState.ready") };
});
const name = computed(() => rowName(props.row.values) || t("orphans.import.rows.noName"));
const changes = computed(() => (props.row.changes ?? []).map((key) => fieldLabel(key, t, te) || key).join(", "));
const facts = computed(() =>
  rowFacts(props.row, props.fieldOrder).map(([key, value]) => ({
    key,
    label: fieldLabel(key, t, te) || key,
    text: valueText(key, value, t, te, (iso) => fmt.date(iso)),
  })));
</script>

<template>
  <li class="space-y-v2-4 px-v2-12 py-v2-8" :data-testid="`import-row-${row.row}`">
    <div class="flex flex-wrap items-baseline justify-between gap-v2-8">
      <p class="min-w-0 text-v2-body">
        <span class="text-v2-caption tabular-nums text-v2-muted">{{ t("orphans.import.rows.row", { n: row.row }) }}</span>
        <span class="ms-v2-8 font-v2-strong text-v2-strong">{{ name }}</span>
      </p>
      <UiStatusBadge :family="badge.family" :label="badge.label" />
    </div>
    <ul v-if="row.errors.length || row.warnings.length" class="space-y-v2-4 text-v2-body-sm">
      <li v-for="(issue, i) in row.errors" :key="`e${i}`" class="text-v2-problem" data-testid="import-row-error">{{ issueText(issue, t, te) }}</li>
      <li v-for="(issue, i) in row.warnings" :key="`w${i}`" class="text-v2-text" data-testid="import-row-warning">{{ issueText(issue, t, te) }}</li>
    </ul>
    <p v-if="row.action === 'update' && changes" class="text-v2-body-sm text-v2-text" data-testid="import-row-changes">{{ t("orphans.import.rows.willChange", { fields: changes }) }}</p>
    <p v-if="row.duplicate" class="text-v2-body-sm text-v2-waiting" data-testid="import-row-duplicate">{{ duplicateText(row.duplicate, t) }}</p>
    <p v-if="row.existing_household" class="flex items-center gap-v2-4 text-v2-caption text-v2-muted" data-testid="import-row-household">
      <Home class="size-3.5 shrink-0" aria-hidden="true" /> {{ t("orphans.import.rows.existingHousehold") }}
    </p>
    <p v-if="row.hidden.length" class="flex items-center gap-v2-4 text-v2-caption text-v2-muted" data-testid="import-row-hidden">
      <Lock class="size-3.5 shrink-0" aria-hidden="true" /> {{ t("orphans.import.rows.hidden") }}
    </p>
    <details v-if="facts.length" class="text-v2-body-sm">
      <summary class="min-h-8 cursor-pointer text-v2-muted">{{ t("orphans.import.rows.details") }}</summary>
      <dl class="mt-v2-4 grid grid-cols-1 gap-x-v2-16 gap-y-v2-4 sm:grid-cols-2" data-testid="import-row-facts">
        <div v-for="fact in facts" :key="fact.key" class="flex min-w-0 gap-v2-8">
          <dt class="shrink-0 text-v2-muted">{{ fact.label }}</dt>
          <dd class="min-w-0 break-words text-v2-text">{{ fact.text }}</dd>
        </div>
      </dl>
    </details>
  </li>
</template>
