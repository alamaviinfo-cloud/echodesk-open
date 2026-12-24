<script setup lang="ts">
import { ChevronDown, ShieldCheck } from "lucide-vue-next";

// Privacy notice and explicit consent: the text folds to a few lines, the tick is required to send.
defineProps<{ text: string; charityName: string; privacyUrl?: string; error?: boolean }>();
const model = defineModel<boolean>({ required: true });

const { t } = useI18n();
const expanded = ref(false);
</script>

<template>
  <section class="space-y-3 rounded-xl border border-border bg-slate-50 p-4" data-field="consent" data-testid="apply-consent">
    <h3 class="flex items-center gap-2 text-sm font-semibold text-slate-800">
      <ShieldCheck class="size-4 text-emerald-600" aria-hidden="true" /> {{ t("apply.consentTitle") }}
    </h3>
    <p
      id="apply-consent-text"
      class="whitespace-pre-line text-sm leading-relaxed text-slate-600"
      :class="expanded ? '' : 'line-clamp-4'"
      data-testid="apply-consent-text"
    >{{ text }}</p>
    <div class="flex flex-wrap items-center gap-x-4 gap-y-1">
      <button
        type="button"
        class="inline-flex min-h-11 items-center gap-1 text-sm font-medium text-primary-700 underline-offset-2 hover:underline"
        :aria-expanded="expanded"
        aria-controls="apply-consent-text"
        @click="expanded = !expanded"
      >
        {{ expanded ? t("apply.consentLess") : t("apply.consentMore") }}
        <ChevronDown class="size-4 transition-transform duration-150" :class="expanded ? 'rotate-180' : ''" aria-hidden="true" />
      </button>
      <a v-if="privacyUrl" :href="privacyUrl" target="_blank" rel="noopener" class="text-sm font-medium text-primary-700 underline underline-offset-2">
        {{ t("publicPage.privacyPolicyLink") }}
      </a>
    </div>
    <label
      class="flex min-h-12 cursor-pointer items-start gap-3 rounded-xl border bg-white px-3.5 py-3 text-base"
      :class="error ? 'border-rose-400 ring-2 ring-rose-100' : 'border-border'"
    >
      <input
        v-model="model"
        type="checkbox"
        class="mt-0.5 size-5 shrink-0 rounded border-slate-300"
        :aria-invalid="error ? 'true' : undefined"
        aria-describedby="apply-consent-text"
        data-testid="apply-consent-box"
      />
      <span class="leading-snug text-slate-800">{{ t("apply.consentAgree", { charity: charityName }) }}</span>
    </label>
    <p v-if="error" class="text-sm text-rose-700" role="alert">{{ t("apply.errors.consent") }}</p>
  </section>
</template>
