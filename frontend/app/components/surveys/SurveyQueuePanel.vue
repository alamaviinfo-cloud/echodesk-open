<script setup lang="ts">
import { computed } from "vue";
import { AlertTriangle, CloudUpload, Pencil, Send, ShieldAlert, Trash2 } from "lucide-vue-next";
import type { QueuedResponse } from "~/utils/surveys/surveyDb";
import { anyText, uiSurveyLang } from "~/utils/surveys/text";

/**
 * Responses waiting on this device: queued ones go out by themselves when the network comes back ("Send now"
 * tries at once), refused ones wait for "Edit" or "Delete". Says where they are kept and what sign-out does.
 */
const props = defineProps<{ entries: QueuedResponse[]; persistent: boolean; syncing: boolean; online: boolean; lastError: string | null }>();
const emit = defineEmits<{ send: []; edit: [entry: QueuedResponse]; remove: [entry: QueuedResponse] }>();
const { t, locale } = useI18n();
const api = useApi();
const fmt = useFormat();
const queued = computed(() => props.entries.filter((e) => e.status === "queued").length);
const title = (entry: QueuedResponse) => anyText(entry.survey_title, uiSurveyLang(locale.value), entry.default_language);
const errorText = (code: string | null) => (code ? api.resolveError({ detail: code }) : "");
</script>

<template>
  <section class="space-y-3" aria-labelledby="survey-queue-title" data-testid="survey-queue">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <h2 id="survey-queue-title" class="flex items-center gap-2 text-base font-semibold">
        <CloudUpload class="size-5 text-muted-foreground" aria-hidden="true" /> {{ t("surveys.collect.queueTitle", { n: entries.length }, entries.length) }}
      </h2>
      <UiButton v-if="queued" size="sm" class="min-h-11" :loading="syncing" :disabled="!online" data-testid="survey-send-now" @click="emit('send')">
        <Send class="size-4 rtl:-scale-x-100" aria-hidden="true" /> {{ t("surveys.collect.sendNow") }}
      </UiButton>
    </div>
    <p v-if="!persistent" class="flex items-start gap-2 rounded-lg border border-warning-border bg-warning-surface px-3 py-2 text-sm text-warning" data-testid="survey-shared-notice">
      <ShieldAlert class="mt-0.5 size-4 shrink-0" aria-hidden="true" /> {{ t("surveys.collect.sharedDevice") }}
    </p>
    <p v-else class="text-sm text-muted-foreground">{{ t("surveys.collect.signOutNote") }}</p>
    <p v-if="queued && !online" class="text-sm text-muted-foreground">{{ t("surveys.collect.offlineQueued") }}</p>
    <p v-else-if="queued && lastError" class="text-sm text-warning">{{ t("surveys.collect.retrying") }}</p>

    <ul class="divide-y divide-border rounded-xl border border-border bg-card">
      <li v-for="entry in entries" :key="entry.client_uuid" class="space-y-2 px-3.5 py-3" :data-entry="entry.client_uuid">
        <div class="flex flex-wrap items-center gap-2">
          <p class="min-w-0 flex-1 truncate font-medium">{{ title(entry) }}</p>
          <UiBadge :variant="entry.status === 'failed' ? 'danger' : 'warning'">{{ t(`surveys.collect.status.${entry.status}`) }}</UiBadge>
        </div>
        <p class="text-sm text-muted-foreground">{{ fmt.dateTime(entry.response.submitted_at ?? entry.created_at) }}<template v-if="entry.response.location_label"> · {{ entry.response.location_label }}</template></p>
        <template v-if="entry.status === 'failed'">
          <p class="flex items-start gap-2 text-sm text-danger" data-testid="survey-entry-error">
            <AlertTriangle class="mt-0.5 size-4 shrink-0" aria-hidden="true" /> {{ errorText(entry.error) }}
          </p>
          <div class="flex gap-2">
            <UiButton size="sm" variant="outline" class="min-h-11" data-testid="survey-entry-edit" @click="emit('edit', entry)">
              <Pencil class="size-4" aria-hidden="true" /> {{ t("surveys.collect.edit") }}
            </UiButton>
            <UiButton size="sm" variant="ghost" class="min-h-11 text-danger" data-testid="survey-entry-remove" @click="emit('remove', entry)">
              <Trash2 class="size-4" aria-hidden="true" /> {{ t("surveys.collect.remove") }}
            </UiButton>
          </div>
        </template>
      </li>
    </ul>
  </section>
</template>
