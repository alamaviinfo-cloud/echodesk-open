<script setup lang="ts">
/**
 * The "no permission" state of a page that opens but may not show its content: the page says when and why; this draws
 * the sheet, with who to ask and the way back. Attributes such as `data-testid` go on the sheet.
 */
defineOptions({ inheritAttrs: false });
defineProps<{ reason: string; backTo?: string; backLabel?: string }>();
const { t } = useI18n();
</script>

<template>
  <section v-bind="$attrs" class="cam-locked cam-rise" role="status" data-cam-noaccess>
    <span class="cam-locked-icon"><CamStatusRings kind="forbidden" /></span>
    <h2 class="cam-locked-title">{{ t("ui.cam.status.forbidden.title") }}</h2>
    <p class="cam-locked-text">{{ reason }}</p>
    <p class="cam-locked-text">{{ t("ui.cam.status.forbidden.body") }}</p>
    <div v-if="backTo" class="cam-locked-actions">
      <NuxtLink :to="backTo" class="cam-btn cam-btn--outline cam-btn--md inline-flex items-center" data-testid="cam-noaccess-back">{{ backLabel }}</NuxtLink>
    </div>
  </section>
</template>
