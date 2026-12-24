<script setup lang="ts">
import { TriangleAlert, WifiOff } from "lucide-vue-next";

/**
 * A line above the collect page's content: `offline` (no network, or rounds from this device's copy) or `elsewhere`
 * (the open form belongs to another organization than the one open now; it is sent only there).
 */
defineProps<{ kind: "offline" | "elsewhere" }>();
const { t } = useI18n();
</script>

<template>
  <p v-if="kind === 'offline'" class="flex items-start gap-v2-8 rounded-v2-md border border-v2-border bg-v2-subtle px-v2-12 py-v2-8 text-sm" role="status" data-testid="assessment-offline">
    <WifiOff class="mt-0.5 size-4 shrink-0" aria-hidden="true" /> {{ t("assessments.collect.offline") }}
  </p>
  <p v-else class="flex items-start gap-v2-8 rounded-v2-md border border-v2-waiting-border bg-v2-waiting-surface px-v2-12 py-v2-8 text-sm text-v2-waiting" role="status" data-testid="assessment-elsewhere">
    <TriangleAlert class="mt-0.5 size-4 shrink-0" aria-hidden="true" /> {{ t("assessments.cam.collectElsewhere") }}
  </p>
</template>
