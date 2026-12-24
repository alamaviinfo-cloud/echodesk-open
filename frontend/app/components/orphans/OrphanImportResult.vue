<script setup lang="ts">
import { computed } from "vue";
import { CheckCircle2, ClipboardCheck, FlaskConical, List } from "lucide-vue-next";
import type { ImportResult, ImportResultRow } from "~/types/orphans";
import type { StatusFamily } from "~/utils/status";
import { duplicateText, fieldLabel, issueText, resultRowsInOrder } from "~/utils/orphanImport";

// What a dry run would do (nothing saved) or what the import did: the counts, each row's outcome with its reason or
// its new file number, and after a real import the way to the list and to the open items.
const props = defineProps<{ result: ImportResult }>();

const { t, te } = useI18n();
const fmt = useFormat();
const FAMILY: Record<ImportResultRow["result"], StatusFamily> = { created: "done", updated: "done", unchanged: "closed", skipped: "waiting", failed: "problem" };
// Update mode also counts the files it updated and the ones that already said the same.
const counts = computed(() =>
  props.result.on_existing === "update" ? (["created", "updated", "unchanged", "skipped", "failed"] as const) : (["created", "skipped", "failed"] as const));
const LINK = "inline-flex min-h-10 items-center gap-v2-8 rounded-v2-sm border border-v2-border bg-v2-surface px-v2-12 text-v2-body font-v2-strong text-v2-text hover:bg-v2-subtle [@media(pointer:coarse)]:min-h-11";
const rows = computed(() => resultRowsInOrder(props.result.rows));

function reason(row: ImportResultRow): string {
  if (row.result === "skipped" && row.duplicate) return duplicateText(row.duplicate, t);
  if (row.result === "updated" && row.fields?.length) {
    const changed = t("orphans.import.result.changedFields", { fields: row.fields.map((key) => fieldLabel(key, t, te) || key).join(", ") });
    return [changed, ...(row.warnings ?? []).map((issue) => issueText(issue, t, te))].join(" · ");
  }
  // A created row comes without `errors`; its `warnings` say a legacy status was not kept (the file is a candidate).
  return [...(row.errors ?? []), ...(row.warnings ?? [])].map((issue) => issueText(issue, t, te)).join(", ");
}
</script>

<template>
  <div class="space-y-v2-12" :data-testid="result.dry_run ? 'import-trial-result' : 'import-done-result'">
    <div
      class="flex items-start gap-v2-12 rounded-v2-md border p-v2-12"
      :class="result.dry_run ? 'border-v2-border bg-v2-subtle' : 'border-v2-done-border bg-v2-done-surface'"
    >
      <component :is="result.dry_run ? FlaskConical : CheckCircle2" class="mt-0.5 size-5 shrink-0" :class="result.dry_run ? 'text-v2-muted' : 'text-v2-done'" aria-hidden="true" />
      <div class="min-w-0 space-y-v2-4">
        <p class="font-v2-strong text-v2-strong" role="status">
          {{ result.dry_run ? t("orphans.import.result.trialTitle") : result.on_existing === "update" ? t("orphans.import.result.doneUpdateTitle", { created: result.created, updated: result.updated }) : t("orphans.import.result.doneTitle", { n: result.created }) }}
        </p>
        <p class="text-v2-body-sm text-v2-muted">{{ result.dry_run ? t("orphans.import.result.trialHint") : t("orphans.import.result.undoHint") }}</p>
      </div>
    </div>

    <dl class="grid gap-v2-8" :class="counts.length > 3 ? 'grid-cols-2 sm:grid-cols-5' : 'grid-cols-3'">
      <div v-for="key in counts" :key="key" class="rounded-v2-md border border-v2-border bg-v2-surface px-v2-12 py-v2-8" :data-testid="`import-count-${key}`">
        <dt class="text-v2-caption text-v2-muted">{{ t(`orphans.import.result.${key}`) }}</dt>
        <dd class="text-v2-title font-v2-strong tabular-nums" :class="key === 'failed' && result.failed ? 'text-v2-problem' : 'text-v2-strong'">{{ fmt.number(result[key]) }}</dd>
      </div>
    </dl>

    <div v-if="!result.dry_run" class="space-y-v2-8">
      <p v-if="result.open_items" class="text-v2-body-sm text-v2-text" data-testid="import-open-items">{{ t("orphans.import.result.openItems", { n: result.open_items }) }}</p>
      <div class="flex flex-wrap gap-v2-8">
        <NuxtLink to="/orphans" :class="LINK" data-testid="import-to-list"><List class="size-4" aria-hidden="true" /> {{ t("orphans.import.result.toList") }}</NuxtLink>
        <NuxtLink v-if="result.open_items" :to="{ path: '/orphans', query: { tab: 'open' } }" :class="LINK" data-testid="import-to-open-items">
          <ClipboardCheck class="size-4" aria-hidden="true" /> {{ t("orphans.import.result.toOpenItems") }}
        </NuxtLink>
      </div>
    </div>

    <details v-if="rows.length" :open="result.failed + result.skipped > 0" class="rounded-v2-md border border-v2-border bg-v2-surface">
      <summary class="min-h-10 cursor-pointer px-v2-12 py-v2-8 text-v2-body-sm font-v2-strong text-v2-text">{{ t("orphans.import.result.rows") }}</summary>
      <ul class="max-h-80 divide-y divide-v2-border overflow-y-auto border-t border-v2-border">
        <li
          v-for="row in rows"
          :key="row.row"
          class="flex flex-wrap items-baseline gap-x-v2-8 gap-y-v2-4 px-v2-12 py-v2-8 text-v2-body-sm"
          :data-testid="`import-result-row-${row.row}`"
        >
          <span class="tabular-nums text-v2-muted">{{ t("orphans.import.rows.row", { n: row.row }) }}</span>
          <span class="font-v2-strong text-v2-strong">{{ row.name || t("orphans.import.rows.noName") }}</span>
          <UiStatusBadge :family="FAMILY[row.result]" :label="t(`orphans.import.result.${row.result}`)" />
          <NuxtLink v-if="row.orphan_id && row.file_number" :to="`/orphans/${row.orphan_id}`" class="font-mono text-v2-brand-text underline-offset-2 hover:underline">
            {{ row.file_number }}
          </NuxtLink>
          <span v-if="reason(row)" class="basis-full text-v2-muted" data-testid="import-result-reason">{{ reason(row) }}</span>
        </li>
      </ul>
    </details>
  </div>
</template>
