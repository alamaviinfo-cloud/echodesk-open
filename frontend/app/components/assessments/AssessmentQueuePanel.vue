<script setup lang="ts" generic="Entry extends QueuePanelEntry">
import { computed } from "vue";
import { AlertTriangle, CloudUpload, Pencil, Send, ShieldAlert, Trash2 } from "lucide-vue-next";
import type { QueuePanelEntry } from "~/utils/offlineQueue";

/**
 * Assessments waiting on this device: queued ones go out by themselves when the network is back ("Send now"
 * tries at once), refused ones wait for "Edit" (back into the form, sent with a new key) or "Delete". Says where
 * they are kept and what signing out does. Orphan visits show their queue here too: any entry of the shared offline
 * queue with a title line (`household_label`) and a second line (`round_name`).
 */
const props = defineProps<{ entries: Entry[]; persistent: boolean; syncing: boolean; online: boolean; lastError: string | null }>();
const emit = defineEmits<{ send: []; edit: [entry: Entry]; remove: [entry: Entry] }>();
const { t } = useI18n();
const api = useApi();
const fmt = useFormat();
const queued = computed(() => props.entries.filter((e) => e.status === "queued").length);
const errorText = (code: string | null) => (code ? api.resolveError({ detail: code }) : "");
</script>

<template>
  <section class="space-y-v2-12" aria-labelledby="assessment-queue-title" data-testid="assessment-queue">
    <div class="flex flex-wrap items-center justify-between gap-v2-8">
      <h2 id="assessment-queue-title" class="flex items-center gap-v2-8 text-base font-semibold">
        <CloudUpload class="size-5 text-v2-muted" aria-hidden="true" /> {{ t("assessments.collect.queueTitle", { n: entries.length }, entries.length) }}
      </h2>
      <UiButton v-if="queued" size="sm" class="min-h-11" :loading="syncing" :disabled="!online" data-testid="assessment-send-now" @click="emit('send')">
        <Send class="size-4 rtl:-scale-x-100" aria-hidden="true" /> {{ t("assessments.collect.sendNow") }}
      </UiButton>
    </div>
    <p v-if="!persistent" class="flex items-start gap-v2-8 rounded-v2-md border border-v2-waiting-border bg-v2-waiting-surface px-v2-12 py-v2-8 text-sm text-v2-waiting" data-testid="assessment-shared-notice">
      <ShieldAlert class="mt-0.5 size-4 shrink-0" aria-hidden="true" /> {{ t("assessments.collect.sharedDevice") }}
    </p>
    <p v-else class="text-sm text-v2-muted">{{ t("assessments.collect.signOutNote") }}</p>
    <p v-if="queued && !online" class="text-sm text-v2-muted">{{ t("assessments.collect.offlineQueued") }}</p>
    <p v-else-if="queued && lastError" class="text-sm text-v2-waiting">{{ t("assessments.collect.retrying") }}</p>
    <ul class="divide-y divide-border rounded-v2-md border border-v2-border bg-v2-surface">
      <li v-for="entry in entries" :key="entry.client_uuid" class="space-y-v2-8 px-v2-12 py-v2-12" :data-entry="entry.client_uuid">
        <div class="flex flex-wrap items-center gap-v2-8">
          <p class="min-w-0 flex-1 truncate font-medium">{{ entry.household_label || t("assessments.collect.newHousehold") }}</p>
          <UiStatusBadge :family="entry.status === 'failed' ? 'problem' : 'waiting'" :label="t(`assessments.collect.status.${entry.status}`)" />
        </div>
        <p class="text-sm text-v2-muted">{{ entry.round_name }} · {{ fmt.dateTime(entry.created_at) }}</p>
        <template v-if="entry.status === 'failed'">
          <p class="flex items-start gap-v2-8 text-sm text-danger" data-testid="assessment-entry-error">
            <AlertTriangle class="mt-0.5 size-4 shrink-0" aria-hidden="true" /> {{ errorText(entry.error) }}
          </p>
          <div class="flex gap-v2-8">
            <UiButton size="sm" variant="outline" class="min-h-11" data-testid="assessment-entry-edit" @click="emit('edit', entry)">
              <Pencil class="size-4" aria-hidden="true" /> {{ t("assessments.collect.edit") }}
            </UiButton>
            <UiButton size="sm" variant="ghost" class="min-h-11 text-danger" data-testid="assessment-entry-remove" @click="emit('remove', entry)">
              <Trash2 class="size-4" aria-hidden="true" /> {{ t("assessments.collect.remove") }}
            </UiButton>
          </div>
        </template>
      </li>
    </ul>
  </section>
</template>
