<script setup lang="ts">
import { MousePointerClick } from "lucide-vue-next";

/** Settings with no section open: beside the list (from `md`) a short "pick a section". */
const { t } = useI18n();
</script>

<template>
  <div class="space-y-v2-24" data-testid="settings-cam-lede">
    <div class="max-md:hidden flex items-start gap-v2-12 py-v2-8">
      <MousePointerClick class="mt-0.5 size-5 shrink-0 text-v2-muted rtl:-scale-x-100" aria-hidden="true" />
      <div>
        <p class="text-v2-title-sm font-v2-strong text-v2-strong">{{ t("settings.cam.pickTitle") }}</p>
        <p class="mt-v2-4 max-w-prose text-v2-body text-v2-muted">{{ t("settings.cam.pickText") }}</p>
      </div>
    </div>
  </div>
</template>
