<script setup lang="ts">
import { computed } from "vue";
import { CheckCircle2, ChevronRight } from "lucide-vue-next";
import type { CollectSurvey } from "~/types/surveys";
import { anyText, uiSurveyLang } from "~/utils/surveys/text";

// One survey I may fill: the whole card opens it (phone-sized target).
const props = defineProps<{ survey: CollectSurvey }>();
const { t, locale } = useI18n();
const fmt = useFormat();
const lang = computed(() => uiSurveyLang(locale.value));
const done = computed(() => props.survey.answered && !props.survey.modes.includes("field"));
</script>

<template>
  <li class="relative flex items-center gap-3 rounded-xl border border-border bg-card px-4 py-3.5 transition-colors duration-150 hover:bg-muted" :data-survey="survey.id">
    <div class="min-w-0 flex-1 space-y-1">
      <NuxtLink :to="`/surveys/collect/${survey.id}`" class="block font-semibold leading-snug text-foreground after:absolute after:inset-0 focus-visible:outline-none">
        {{ anyText(survey.title, lang, survey.default_language) }}
      </NuxtLink>
      <div class="flex flex-wrap items-center gap-1.5 text-sm text-muted-foreground">
        <UiBadge v-for="mode in survey.modes" :key="mode" :variant="mode === 'field' ? 'info' : 'default'">{{ t(`surveys.modes.${mode}`) }}</UiBadge>
        <UiBadge v-if="survey.status === 'draft'" variant="warning">{{ t("surveys.status.draft") }}</UiBadge>
        <span v-if="survey.closes_at">{{ t("surveys.collect.closes", { date: fmt.date(survey.closes_at) }) }}</span>
      </div>
    </div>
    <span v-if="done" class="flex items-center gap-1 text-sm text-success"><CheckCircle2 class="size-4" aria-hidden="true" /> {{ t("surveys.collect.answered") }}</span>
    <ChevronRight v-else class="size-5 shrink-0 text-muted-foreground rtl:-scale-x-100" aria-hidden="true" />
  </li>
</template>
