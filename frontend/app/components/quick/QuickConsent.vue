<script setup lang="ts">
import { ExternalLink, ShieldCheck } from "lucide-vue-next";

/** The person agreed to their data being recorded — required before saving. */
defineProps<{ error?: string }>();
const model = defineModel<boolean>({ required: true });
const { t } = useI18n();
const charity = useCharity();
</script>

<template>
  <div
    class="rounded-2xl border p-4"
    :class="error ? 'border-red-300 bg-red-50/60' : model ? 'border-emerald-200 bg-emerald-50/60' : 'border-border bg-card'"
    data-testid="quick-consent"
  >
    <label class="flex cursor-pointer items-start gap-3">
      <input
        v-model="model"
        type="checkbox"
        class="mt-0.5 size-6 shrink-0 accent-primary-600"
        :aria-invalid="!!error || undefined"
        data-testid="quick-consent-checkbox"
      >
      <span class="text-base">
        <span class="flex items-center gap-1.5 font-semibold"><ShieldCheck class="size-4 text-emerald-600" aria-hidden="true" /> {{ t("quick.consent.title") }}</span>
        <span class="mt-1 block text-sm text-slate-600">{{ t("quick.consent.text") }}</span>
      </span>
    </label>
    <a
      v-if="charity.current.value?.privacy_policy_url"
      :href="charity.current.value.privacy_policy_url"
      target="_blank"
      rel="noopener"
      class="ml-9 mt-2 inline-flex min-h-11 items-center gap-1 text-sm font-medium text-primary-700 underline-offset-2 hover:underline"
    >
      {{ t("quick.consent.policy") }} <ExternalLink class="size-3.5" aria-hidden="true" />
    </a>
    <p v-if="error" class="ml-9 mt-1 text-sm font-medium text-destructive" role="alert">{{ error }}</p>
  </div>
</template>
