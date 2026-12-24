<script setup lang="ts">
import { useBrand } from "~/composables/useBrand";

/**
 * The product's side of the glass sign-in face: logo B and
 * the live product name, the product's words, and the echo rings on the light field. Never a tenant's name or logo: the
 * organization is chosen after sign-in, and a shared device must not show whose it was (signed out, the accent is the
 * default brand's).
 */
const { t } = useI18n();
const { name: appName } = useBrand();
// Twelve rings: each 1.45 × the last, fading outwards.
const RINGS = Array.from({ length: 12 }, (_, i) => ({ r: +(18 * 1.45 ** i).toFixed(1), opacity: Math.max(0.14, 1 - i * 0.075).toFixed(2) }));
</script>

<template>
  <div class="cam-auth-brand" data-testid="cam-auth-brand">
    <div class="cam-auth-rings" aria-hidden="true">
      <svg viewBox="-1200 -1200 2400 2400" focusable="false">
        <circle v-for="ring in RINGS" :key="ring.r" cx="0" cy="0" :r="ring.r" :stroke-opacity="ring.opacity" />
        <circle class="cam-auth-echo" cx="0" cy="0" r="18" />
        <path class="cam-auth-drop" d="M0 -13c4.4 5.6 7.3 9.9 7.3 13.6a7.3 7.3 0 0 1-14.6 0c0-3.7 2.9-8 7.3-13.6Z" />
      </svg>
    </div>
    <div class="cam-auth-lockup">
      <CamLogoMark :size="32" />
      <span>{{ appName }}</span>
    </div>
    <div class="cam-auth-words">
      <p class="cam-auth-tagline">{{ t("auth.heroTitle") }}</p>
      <p class="cam-auth-sub">{{ t("auth.heroSubtitle") }}</p>
    </div>
  </div>
</template>
