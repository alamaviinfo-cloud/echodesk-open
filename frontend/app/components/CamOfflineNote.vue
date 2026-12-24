<script setup lang="ts">
import { WifiOff } from "lucide-vue-next";
import { useOnlineStatus } from "~/composables/useOnlineStatus";

// The field area and the quick flows have no offline mode, so a lost
// connection says so up front, opaque, before anything is typed or sent; nothing is kept on the device.
defineProps<{ text: string }>();
const online = useOnlineStatus();
</script>

<template>
  <p v-if="!online" class="flex items-start gap-v2-8 rounded-v2-10 border border-v2-problem-border bg-v2-surface px-v2-12 py-v2-8 text-v2-body-sm text-v2-problem" role="status" data-testid="cam-offline">
    <WifiOff class="mt-0.5 size-4 shrink-0" aria-hidden="true" /> {{ text }}
  </p>
</template>
