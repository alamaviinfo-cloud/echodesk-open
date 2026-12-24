<script setup lang="ts">
import { computed, ref } from "vue";
import type { ImportHousehold, ImportProblem, ImportSummary } from "~/types/assessments";
import { importCodeKey, importFieldLabelKey } from "~/utils/assessments/importFields";
import type { StatusFamily } from "~/utils/status";

/** The households of a file (preview, dry run or import): summary numbers, then each with its outcome and problems. */
const props = defineProps<{ households: ImportHousehold[]; summary: ImportSummary; outcome: boolean }>();
const { t } = useI18n();
const fmt = useFormat();
const onlyProblems = ref(false);
const shown = computed(() => (onlyProblems.value ? props.households.filter((h) => h.errors.length || h.warnings.length || h.result === "failed") : props.households));
const RESULT: Record<string, StatusFamily> = { created: "done", failed: "problem", skipped: "closed" };

const fieldText = (field: string) => {
  const key = importFieldLabelKey(field.split(".")[0] === "members" ? "member_name" : field);
  return key ? t(key) : "";
};
const problemText = (problem: ImportProblem) => {
  const field = fieldText(problem.field);
  return [t("assessments.import.rowN", { n: problem.row }), field, t(importCodeKey(problem.code))].filter(Boolean).join(" · ");
};
const numbers = computed(() => {
  const s = props.summary;
  const list: [string, number][] = [["households", s.households], ["people", s.people], ["existing", s.existing_households], ["skipped", s.skipped], ["errors", s.errors]];
  if (props.outcome) list.push(["created", s.created ?? 0], ["failed", s.failed ?? 0], ["review", s.review ?? 0]);
  return list;
});
</script>

<template>
  <div class="space-y-v2-12" data-testid="import-households">
    <dl class="grid grid-cols-[repeat(auto-fill,minmax(8rem,1fr))] gap-v2-8">
      <div v-for="[key, n] in numbers" :key="key" class="rounded-v2-md border border-v2-border bg-v2-surface px-v2-12 py-v2-8">
        <dt class="text-xs text-v2-muted">{{ t(`assessments.import.summary.${key}`) }}</dt>
        <dd class="text-v2-title-sm font-v2-strong tabular-nums" :data-testid="`import-sum-${key}`">{{ fmt.number(n) }}</dd>
      </div>
    </dl>
    <label class="inline-flex min-h-11 items-center gap-v2-8 text-sm">
      <input v-model="onlyProblems" type="checkbox" class="size-4 accent-primary-600"> {{ t("assessments.import.onlyProblems") }}
    </label>
    <ul class="divide-y divide-border rounded-v2-md border border-v2-border">
      <li v-for="household in shown" :key="`${household.ref}-${household.rows[0]}`" class="space-y-v2-4 px-v2-12 py-v2-8 text-sm">
        <div class="flex flex-wrap items-center gap-v2-8">
          <span class="font-mono font-medium">{{ household.ref || "—" }}</span>
          <span v-if="household.head_name">{{ household.head_name }}</span>
          <span class="tabular-nums text-v2-muted">{{ t("assessments.import.peopleN", { n: household.members }, household.members) }}</span>
          <UiStatusBadge v-if="household.existing_household" family="brand" :label="t('assessments.import.existing')" />
          <UiStatusBadge v-if="household.result" :family="RESULT[household.result] ?? 'closed'" :label="t(`assessments.import.result.${household.result}`)" />
          <span v-if="household.code" class="font-mono text-v2-muted">→ {{ household.code }}</span>
          <span v-if="household.review" class="text-v2-waiting">{{ t("assessments.list.reviewCount", { n: household.review }, household.review) }}</span>
        </div>
        <ul v-if="household.errors.length || household.warnings.length" class="space-y-0.5">
          <li v-for="(problem, i) in household.errors" :key="`e${i}`" class="text-danger">{{ problemText(problem) }}</li>
          <li v-for="(problem, i) in household.warnings" :key="`w${i}`" class="text-v2-waiting">{{ problemText(problem) }}</li>
        </ul>
      </li>
    </ul>
  </div>
</template>
