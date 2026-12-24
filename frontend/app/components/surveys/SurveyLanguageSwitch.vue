<script setup lang="ts">
import type { SurveyLang } from "~/types/surveys";

// The survey's own languages, each named in itself (a respondent finds theirs whatever is shown now).
defineProps<{ languages: SurveyLang[]; label: string }>();
const model = defineModel<SurveyLang>({ required: true });
const NATIVE: Record<SurveyLang, string> = { tr: "Türkçe", en: "English", ar: "العربية" };
</script>

<template>
  <div v-if="languages.length > 1" role="group" :aria-label="label" class="inline-flex rounded-xl border border-border bg-card p-1" data-testid="survey-language-switch">
    <button
      v-for="code in languages"
      :key="code"
      type="button"
      :lang="code"
      :aria-pressed="model === code"
      class="min-h-10 rounded-lg px-3 text-sm font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring [@media(pointer:coarse)]:min-h-11"
      :class="model === code ? 'bg-primary text-primary-foreground' : 'text-foreground hover:bg-muted'"
      :data-lang="code"
      @click="model = code"
    >
      {{ NATIVE[code] }}
    </button>
  </div>
</template>
