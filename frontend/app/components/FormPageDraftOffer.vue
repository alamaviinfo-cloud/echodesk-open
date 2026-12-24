<script setup lang="ts">
import { History } from "lucide-vue-next";

/** "You have an unfinished record": a draft of this form found on the device, offered before anything is written over it. */
defineProps<{ at: string }>();
const emit = defineEmits<{ resume: []; discard: [] }>();
const { t } = useI18n();
const format = useFormat();
</script>

<template>
  <div class="mb-v2-16 flex flex-wrap items-center gap-x-v2-16 gap-y-v2-8 rounded-v2-md border border-v2-border bg-v2-brand-soft px-v2-16 py-v2-12" role="status" data-testid="form-page-draft-offer">
    <p class="flex min-w-0 flex-1 items-center gap-v2-8 text-v2-body-sm text-v2-text">
      <History class="size-4 shrink-0 text-v2-brand-text" aria-hidden="true" />
      <span>{{ t("ui.formPage.draftFound", { time: format.dateTime(at) }) }}</span>
    </p>
    <div class="flex flex-wrap gap-v2-8">
      <UiButton size="sm" data-testid="form-page-draft-resume" @click="emit('resume')">{{ t("ui.formPage.draftResume") }}</UiButton>
      <UiButton size="sm" variant="ghost" data-testid="form-page-draft-discard" @click="emit('discard')">{{ t("ui.formPage.draftDiscard") }}</UiButton>
    </div>
  </div>
</template>
