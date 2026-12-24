<script setup lang="ts">
import { CheckCircle2, History, XCircle } from "lucide-vue-next";
import type { ImportRowResult, VolunteerImportResult } from "~/types/volunteerImport";
import { historyLink, issueText } from "~/utils/volunteerImport";

// What the import did, the rows it could not save, and the way back (one undo step in the history).
// Everyone sees their own changes in the history, so the link is always useful.
const props = defineProps<{ result: VolunteerImportResult }>();
const emit = defineEmits<{ navigate: [] }>();

const { t, te } = useI18n();
const fmt = useFormat();
const COUNTS: ImportRowResult[] = ["created", "updated", "restored", "unchanged", "skipped", "failed"];
const counts = computed(() => {
  const nonZero = COUNTS.filter((key) => props.result[key] > 0);
  return nonZero.length ? nonZero : (["created"] as ImportRowResult[]);
});
const failed = computed(() => props.result.rows.filter((row) => row.result === "failed"));
const written = computed(() => props.result.created + props.result.updated + props.result.restored);
</script>

<template>
  <div class="space-y-4" data-testid="import-result">
    <div class="flex items-start gap-3 rounded-xl border p-3" :class="written ? 'border-emerald-200 bg-emerald-50' : 'border-slate-200 bg-slate-50'">
      <CheckCircle2 class="mt-0.5 size-5 shrink-0" :class="written ? 'text-emerald-700' : 'text-slate-500'" aria-hidden="true" />
      <div class="min-w-0">
        <p class="font-medium text-slate-900" role="status">
          {{ written ? t("volunteerImport.result.title", { n: written }) : t("volunteerImport.result.nothing") }}
        </p>
        <p v-if="result.request_id" class="text-sm text-slate-600">{{ t("volunteerImport.result.undoHint") }}</p>
      </div>
    </div>

    <dl class="grid grid-cols-[repeat(auto-fill,minmax(min(8rem,100%),1fr))] gap-2">
      <div v-for="key in counts" :key="key" class="rounded-lg border border-slate-200 px-3 py-2" :data-testid="`import-count-${key}`">
        <dt class="text-xs text-slate-500">{{ t(`volunteerImport.result.${key}`) }}</dt>
        <dd class="text-lg font-semibold tabular-nums" :class="key === 'failed' ? 'text-red-700' : 'text-slate-900'">
          {{ fmt.number(result[key]) }}
        </dd>
      </div>
    </dl>

    <div v-if="failed.length" class="space-y-1.5">
      <p class="text-sm font-medium text-slate-900">{{ t("volunteerImport.result.failedRows") }}</p>
      <ul class="max-h-48 divide-y divide-slate-100 overflow-y-auto rounded-xl border border-red-200 text-sm">
        <li v-for="row in failed" :key="row.row" class="flex items-start gap-2 px-3 py-2">
          <XCircle class="mt-0.5 size-4 shrink-0 text-red-600" aria-hidden="true" />
          <span class="min-w-0">
            <span class="font-medium">{{ t("volunteerImport.result.row", { n: row.row }) }}</span>
            <span v-if="row.name"> · {{ row.name }}</span>
            <span class="block text-xs text-red-700">{{ row.errors.map((issue) => issueText(issue, t, te)).join(", ") }}</span>
          </span>
        </li>
      </ul>
    </div>

    <NuxtLink
      v-if="result.request_id"
      :to="historyLink(result.request_id)"
      class="inline-flex min-h-10 items-center gap-2 rounded-lg border border-slate-300 px-3 text-sm font-medium text-slate-800 hover:bg-slate-50 [@media(pointer:coarse)]:min-h-11"
      data-testid="import-history-link"
      @click="emit('navigate')"
    >
      <History class="size-4" aria-hidden="true" /> {{ t("volunteerImport.result.history") }}
    </NuxtLink>
  </div>
</template>
