<script setup lang="ts">
import { CheckCircle2 } from "lucide-vue-next";

/** The collect page's end screen: sent, or kept on this device until the network is back (`queued`). */
defineProps<{ queued: boolean }>();
const emit = defineEmits<{ another: []; back: [] }>();
const { t } = useI18n();
</script>

<template>
  <div class="space-y-v2-16 rounded-v2-lg border border-v2-border bg-v2-surface p-v2-16 text-center" data-testid="assessment-done">
    <CheckCircle2 class="mx-auto size-10 text-v2-done" aria-hidden="true" />
    <p class="font-semibold">{{ t(queued ? "assessments.collect.doneQueued" : "assessments.collect.doneSent") }}</p>
    <UiButton class="h-12 w-full" data-testid="assessment-another" @click="emit('another')">{{ t("assessments.collect.another") }}</UiButton>
    <UiButton variant="outline" class="h-12 w-full" @click="emit('back')">{{ t("assessments.collect.backToList") }}</UiButton>
  </div>
</template>
