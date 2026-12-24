<script setup lang="ts">
import { ref } from "vue";
import { ChevronDown, ShieldCheck } from "lucide-vue-next";
import { useSurveyChrome } from "~/composables/useSurveyChrome";

// The survey's consent text (privacy) folded to a few lines; the tick is required to send.
defineProps<{ text: string; charityName: string; privacyUrl?: string; error?: boolean }>();
const model = defineModel<boolean>({ required: true });
const st = useSurveyChrome();
const expanded = ref(false);
</script>

<template>
  <section class="space-y-3 rounded-xl border border-border bg-surface-muted p-4" data-testid="survey-consent">
    <h3 class="flex items-center gap-2 text-sm font-semibold text-foreground">
      <ShieldCheck class="size-4 text-success" aria-hidden="true" /> {{ st("surveys.public.consentTitle") }}
    </h3>
    <p id="survey-consent-text" class="whitespace-pre-line text-sm leading-relaxed text-muted-foreground" :class="expanded ? '' : 'line-clamp-4'">{{ text }}</p>
    <div class="flex flex-wrap items-center gap-x-4 gap-y-1">
      <button type="button" class="inline-flex min-h-11 items-center gap-1 text-sm font-medium text-primary underline-offset-2 hover:underline" :aria-expanded="expanded" aria-controls="survey-consent-text" @click="expanded = !expanded">
        {{ expanded ? st("surveys.public.consentLess") : st("surveys.public.consentMore") }}
        <ChevronDown class="size-4 transition-transform duration-150" :class="expanded ? 'rotate-180' : ''" aria-hidden="true" />
      </button>
      <a v-if="privacyUrl" :href="privacyUrl" target="_blank" rel="noopener" class="text-sm font-medium text-primary underline underline-offset-2">{{ st("surveys.public.privacy") }}</a>
    </div>
    <label class="flex min-h-12 cursor-pointer items-start gap-3 rounded-xl border bg-background px-3.5 py-3 text-base" :class="error ? 'border-danger-border' : 'border-border'">
      <input v-model="model" type="checkbox" class="mt-0.5 size-5 shrink-0 accent-primary-600" :aria-invalid="error ? 'true' : undefined" aria-describedby="survey-consent-text" data-testid="survey-consent-box">
      <span class="leading-snug text-foreground">{{ st("surveys.public.consentAgree", { charity: charityName }) }}</span>
    </label>
    <p v-if="error" class="text-sm text-danger" role="alert">{{ st("surveys.public.consentRequired") }}</p>
  </section>
</template>
