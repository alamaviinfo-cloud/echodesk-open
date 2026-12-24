<script setup lang="ts">
import { computed } from "vue";
import { ExternalLink, MapPin } from "lucide-vue-next";
import type { QuestionType, SurveyLang, SurveyQuestion } from "~/types/surveys";
import { isGpsValue } from "~/utils/surveys/answers";
import { answerText, isHiddenAnswer, isMediaOut, osmLink } from "~/utils/surveys/display";

/** A stored answer, read-only: a lock for withheld sensitive answers, a signed link for photos and signatures. */
const props = defineProps<{ value: unknown; type: QuestionType; question: SurveyQuestion | null; lang: SurveyLang; fallbackLang: SurveyLang; compact?: boolean }>();
const { t } = useI18n();
const fmt = useFormat();
const text = computed(() => answerText(props.value, props.type, props.question, props.lang, props.fallbackLang, { t, number: fmt.number, date: (v) => fmt.date(v) }));
</script>

<template>
  <UiHiddenValue v-if="isHiddenAnswer(value)" :label="compact ? undefined : t('surveys.responses.hidden')" />
  <a v-else-if="isMediaOut(value)" :href="value.url" target="_blank" rel="noopener noreferrer" class="inline-flex items-center gap-1 text-primary underline underline-offset-2">
    {{ t(type === "signature" ? "surveys.responses.openSignature" : "surveys.responses.openPhoto") }} <ExternalLink class="size-3.5" aria-hidden="true" />
  </a>
  <span v-else-if="isGpsValue(value)" class="inline-flex items-center gap-1">
    <MapPin class="size-3.5 text-muted-foreground" aria-hidden="true" />
    <a :href="osmLink(value.lat, value.lng)" target="_blank" rel="noopener noreferrer" class="tabular-nums text-primary underline underline-offset-2" dir="ltr">{{ text }}</a>
  </span>
  <span v-else-if="text" :class="compact ? 'line-clamp-2' : 'whitespace-pre-line'" dir="auto">{{ text }}</span>
  <span v-else class="text-muted-foreground">—</span>
</template>
