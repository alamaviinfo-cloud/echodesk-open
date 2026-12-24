<script setup lang="ts">
import { ShieldAlert, X } from "lucide-vue-next";
import { useTwoFactorBanner } from "~/composables/useTwoFactorBanner";

/**
 * Suggests two-step sign-in to organization owners who don't use it yet (encouraged, never forced). Dismissed for 30 days
 * per person on this device.
 */
const { t } = useI18n();
const { visible, hydrate, dismiss } = useTwoFactorBanner();

onMounted(hydrate);
</script>

<template>
  <!-- One line at every width; phones keep only the action. -->
  <div v-if="visible" class="px-3 pt-2 md:px-6 md:pt-3" data-testid="two-factor-banner">
    <div class="flex min-h-10 items-center gap-2.5 rounded-xl border border-emerald-200 bg-emerald-50 py-1 pe-1 ps-3.5 text-sm text-emerald-900" role="status">
      <ShieldAlert class="size-4 shrink-0" aria-hidden="true" />
      <p class="flex min-w-0 flex-1 items-center gap-2.5">
        <span class="hidden min-w-0 truncate sm:block">{{ t("account.twoFactor.banner") }}</span>
        <NuxtLink to="/account?tab=security" class="min-w-0 truncate font-semibold underline underline-offset-2 sm:shrink-0 sm:no-underline sm:hover:underline">{{ t("account.twoFactor.enable") }}</NuxtLink>
      </p>
      <UiIconButton :label="t('common.close')" size="sm" variant="ghost" class="shrink-0" @click="dismiss">
        <X class="size-4" />
      </UiIconButton>
    </div>
  </div>
</template>
