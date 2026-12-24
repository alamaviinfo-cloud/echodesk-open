<script setup lang="ts">
import type { ScoreAnswer, ScoreCriterionRow } from "~/types/orphanWorkflow";
import { SCORE_ANSWER_FIELDS, SCORE_CODED_FIELDS, scoreAnswerKey, scoreValueText } from "~/utils/orphanWorkflow";

// Which answer gave which points, criterion by criterion. Answers of a level the viewer may not see never reach
// the page: the server drops them, flags the criterion `has_hidden` and leaves out its `raw` and `points` (absent,
// not null); their sum is the score-level `hidden_points` the panel shows. A criterion with weight 0 is off: its
// answers are listed without points, since they add nothing.
defineProps<{ criteria: ScoreCriterionRow[] }>();
const { t, te } = useI18n();
const fmt = useFormat();

const KNOWN: readonly string[] = SCORE_ANSWER_FIELDS;

/** A coded value in words: the orphan class, an income band, housing problems; anything else as it is. */
function word(field: string, code: string): string {
  const key = field === "orphan_class" ? `orphans.classes.${code}` : SCORE_CODED_FIELDS[field] ? `assessments.choices.${SCORE_CODED_FIELDS[field]}.${code}` : "";
  return key && te(key) ? t(key) : code;
}

function answerText(answer: ScoreAnswer): string {
  const key = scoreAnswerKey(answer);
  if (!KNOWN.includes(key)) return t("orphans.score.answers.other");
  return t(`orphans.score.answers.${key}`, { value: scoreValueText(answer.value, (code) => word(answer.field, code)) });
}
</script>

<template>
  <ul class="divide-y divide-v2-border rounded-v2-md border border-v2-border" data-testid="score-criteria">
    <li v-for="row in criteria" :key="row.key" class="space-y-v2-4 px-v2-12 py-v2-8" :data-criterion="row.key">
      <div class="flex items-baseline justify-between gap-v2-8">
        <p class="font-medium">{{ t(`orphans.score.criteria.${row.key}`) }}</p>
        <p class="shrink-0 text-v2-body-sm tabular-nums">
          <template v-if="row.weight && typeof row.points === 'number'"><span class="font-semibold" data-testid="criterion-points">{{ t("orphans.score.points", { n: fmt.number(row.points) }) }}</span> · </template>
          <span class="text-v2-muted">{{ row.weight ? t("orphans.score.weight", { n: fmt.number(row.weight) }) : t("orphans.score.off") }}</span>
        </p>
      </div>
      <ul v-if="row.answers.length" class="space-y-v2-4 text-v2-body-sm">
        <li v-for="(answer, i) in row.answers" :key="i" class="flex justify-between gap-v2-8">
          <span class="min-w-0">{{ answerText(answer) }} <span class="text-v2-muted">({{ t(answer.source === "file" ? "orphans.score.fromFile" : "orphans.score.fromAssessment") }})</span></span>
          <span v-if="row.weight" class="shrink-0 tabular-nums text-v2-muted" data-testid="answer-points">+{{ fmt.number(answer.points) }}</span>
        </li>
      </ul>
      <p v-else-if="!row.has_hidden" class="text-v2-body-sm text-v2-muted">{{ t("orphans.score.noAnswers") }}</p>
      <p v-if="row.has_hidden" class="text-v2-body-sm text-v2-muted" data-testid="score-hidden">{{ t("orphans.score.hiddenHere") }}</p>
    </li>
  </ul>
</template>
