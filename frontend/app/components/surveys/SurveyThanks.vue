<script setup lang="ts">
import { useSurveyChrome } from "~/composables/useSurveyChrome";

// After sending: the survey's thank-you text (or ours); `queued` when it waits on this device for a connection.
// Sent = full drop, waiting on this device = dashed ring.
defineProps<{ text?: string; queued?: boolean }>();
const st = useSurveyChrome();
</script>

<template>
  <div class="cam-public-state py-v2-8" role="status" data-testid="survey-thanks">
    <UiStatusRing :family="queued ? 'waiting' : 'done'" :class="['cam-public-ring', queued ? 'cam-state--waiting' : 'cam-state--done']" />
    <h1 class="cam-public-title">{{ queued ? st("surveys.done.queuedTitle") : st("surveys.done.title") }}</h1>
    <p class="whitespace-pre-line text-base text-muted-foreground">{{ queued ? st("surveys.done.queuedHint") : text || st("surveys.done.defaultThanks") }}</p>
    <div class="mt-v2-8 flex flex-col items-stretch gap-2 sm:flex-row"><slot /></div>
  </div>
</template>
