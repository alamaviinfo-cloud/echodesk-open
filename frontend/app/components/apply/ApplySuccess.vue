<script setup lang="ts">
import { Check, CircleCheck, Copy, Search } from "lucide-vue-next";
import { useCamUi } from "~/composables/useCamUi";
import type { PublicApplicationResult } from "~/types/applications";

// After sending: a warm thank-you, the reference code to keep, and the way to follow the application.
const props = defineProps<{ result: PublicApplicationResult; embed?: boolean }>();

const { t } = useI18n();
const heading = ref<HTMLElement | null>(null);
const copied = ref(false);
const statusLink = computed(() => `/apply/status?code=${encodeURIComponent(props.result.reference_code)}`);

// Classes only; a full drop, the code in a quiet dashed box, the follow link the primary.
const cam = useCamUi();

onMounted(() => heading.value?.focus());

async function copy() {
  try {
    await navigator.clipboard.writeText(props.result.reference_code);
    copied.value = true;
    setTimeout(() => (copied.value = false), 2000);
  } catch {
    /* clipboard blocked: the code is on screen in large type */
  }
}
</script>

<template>
  <UiCard :class="cam ? 'space-y-5 p-v2-24' : 'space-y-5 p-6 text-center sm:p-8'" data-testid="apply-success">
    <UiStatusRing v-if="cam" family="done" class="cam-public-ring cam-state--done" />
    <div v-else class="mx-auto grid size-16 place-items-center rounded-full bg-emerald-100 text-emerald-600" aria-hidden="true">
      <CircleCheck class="size-9" />
    </div>
    <div class="space-y-2">
      <h2 ref="heading" tabindex="-1" :class="cam ? 'cam-public-title focus:outline-none' : 'text-xl font-semibold text-foreground focus:outline-none'">{{ t("apply.successTitle") }}</h2>
      <p class="mx-auto max-w-md whitespace-pre-line text-base leading-relaxed text-slate-600">{{ result.thank_you_text }}</p>
    </div>
    <div :class="cam ? 'cam-public-code max-w-xs space-y-2 p-4' : 'mx-auto max-w-xs space-y-2 rounded-2xl border border-dashed border-primary-300 bg-primary-50/60 p-4'">
      <p class="text-sm font-medium text-slate-600">{{ t("apply.referenceLabel") }}</p>
      <p class="font-mono text-3xl font-bold tracking-widest text-primary-800" data-testid="apply-reference">{{ result.reference_code }}</p>
      <UiButton size="sm" variant="ghost" type="button" @click="copy">
        <Check v-if="copied" class="size-4 text-emerald-600" aria-hidden="true" />
        <Copy v-else class="size-4" aria-hidden="true" />
        {{ copied ? t("publicLink.copied") : t("apply.copyCode") }}
      </UiButton>
    </div>
    <p class="mx-auto max-w-md text-sm text-slate-600">
      {{ result.status_contact === "email" ? t("apply.keepCodeEmail") : t("apply.keepCodePhone") }}
    </p>
    <NuxtLink
      :to="statusLink"
      :target="embed ? '_blank' : undefined"
      :class="cam ? 'cam-btn cam-btn--primary cam-btn--lg inline-flex h-12 items-center gap-2' : 'mx-auto inline-flex h-12 items-center gap-2 rounded-xl bg-primary-600 px-5 text-base font-medium text-white hover:bg-primary-700'"
      data-testid="apply-status-link"
    >
      <Search class="size-5" aria-hidden="true" /> {{ t("apply.trackLink") }}
    </NuxtLink>
  </UiCard>
</template>
