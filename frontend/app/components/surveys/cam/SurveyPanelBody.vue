<script setup lang="ts">
import { computed } from "vue";
import UiStatusBadge from "~/components/ui/StatusBadge.vue";
import PanelFacts, { type PanelFact } from "~/components/PanelFacts.vue";
import type { SurveyListItem } from "~/types/surveys";
import { SURVEY_FAMILY, surveyModeKeys } from "~/utils/surveys/status";

/** What the survey panel shows: the state ring, the responses (large), then purpose, ways and last answer. */
const props = defineProps<{ survey: SurveyListItem }>();

const { t } = useI18n();
const fmt = useFormat();

const facts = computed<PanelFact[]>(() => {
  const s = props.survey;
  const list: PanelFact[] = [{ key: "purpose", label: t("surveys.purpose"), value: t(`surveys.purposes.${s.purpose}`) }];
  const modes = surveyModeKeys(s).map((key) => t(key));
  if (modes.length) list.push({ key: "modes", label: t("surveys.cam.modes"), value: modes.join(", ") });
  if (s.last_response_at) list.push({ key: "last", label: t("surveys.cam.lastResponse"), value: fmt.relative(s.last_response_at) });
  list.push({ key: "version", label: t("surveys.cam.version"), value: `v${s.version_number}` });
  return list;
});
</script>

<template>
  <div class="space-y-v2-24" data-testid="survey-panel-body">
    <UiStatusBadge :family="SURVEY_FAMILY[survey.status]" :label="t(`surveys.status.${survey.status}`)" />
    <p class="text-v2-title font-v2-strong tabular-nums text-v2-strong" data-testid="survey-panel-count">
      {{ t("surveys.responseCount", { n: survey.response_count }, survey.response_count) }}
    </p>
    <PanelFacts :facts="facts" />
  </div>
</template>
