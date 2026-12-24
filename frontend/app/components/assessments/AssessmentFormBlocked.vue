<script setup lang="ts">
import { ShieldAlert } from "lucide-vue-next";

/**
 * The office form cannot open this version: some sections are hidden from this role (`blocked`), or it is not the
 * household's newest version any more (`stale`, with a way to the newest one).
 */
defineProps<{ status: "blocked" | "stale"; latestId: string }>();
const { t } = useI18n();
</script>

<template>
  <div class="flex items-start gap-v2-12 rounded-v2-lg border border-v2-waiting-border bg-v2-waiting-surface p-v2-16" role="alert" :data-testid="`assessment-${status}`">
    <ShieldAlert class="mt-0.5 size-5 shrink-0 text-v2-waiting" aria-hidden="true" />
    <div class="space-y-v2-8 text-sm">
      <p class="font-medium">{{ t(status === "blocked" ? "assessments.form.blockedTitle" : "assessments.form.staleTitle") }}</p>
      <p>{{ t(status === "blocked" ? "assessments.form.blockedText" : "errors.error.assessments.stale_version") }}</p>
      <UiButton v-if="status === 'stale' && latestId" size="sm" variant="outline" @click="navigateTo(`/assessments/${latestId}`)">{{ t("assessments.form.openLatest") }}</UiButton>
    </div>
  </div>
</template>
