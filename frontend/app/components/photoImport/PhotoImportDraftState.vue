<script setup lang="ts">
import { computed } from "vue";
import { CircleAlert, Clock, Archive } from "lucide-vue-next";
import type { PhotoImportDraft } from "~/types/photoImport";
import { isWorking } from "~/utils/photoImport";

/** A draft that is not (or no longer) under review: being read, failed, rejected. The failure's code is worded. */
const props = defineProps<{ draft: PhotoImportDraft }>();
const { t } = useI18n();
const api = useApi();
const fmt = useFormat();

const working = computed(() => isWorking(props.draft.status));
const failure = computed(() => (props.draft.error_code ? api.resolveError({ detail: props.draft.error_code }) : t("errors.generic")));
const expires = computed(() => (props.draft.expires_at ? fmt.date(props.draft.expires_at) : ""));
</script>

<template>
  <div
    v-if="working"
    class="flex items-start gap-v2-12 rounded-v2-md border border-v2-active-border bg-v2-active-surface p-v2-12 text-v2-body-sm text-v2-active"
    role="status"
    aria-live="polite"
    data-testid="photo-import-reading"
  >
    <Clock class="mt-0.5 size-4 shrink-0" aria-hidden="true" />
    <span>{{ t(draft.status === "queued" ? "photoImport.review.queued" : "photoImport.review.reading") }}</span>
  </div>
  <div
    v-else-if="draft.status === 'failed'"
    class="flex items-start gap-v2-12 rounded-v2-md border border-v2-problem-border bg-v2-problem-surface p-v2-12 text-v2-body-sm text-v2-problem"
    role="alert"
    data-testid="photo-import-failed"
  >
    <CircleAlert class="mt-0.5 size-4 shrink-0" aria-hidden="true" />
    <span>
      <span class="block font-v2-strong">{{ t("photoImport.review.failed") }}</span>
      <span class="block">{{ failure }}</span>
    </span>
  </div>
  <div
    v-else-if="draft.status === 'rejected'"
    class="flex items-start gap-v2-12 rounded-v2-md border border-v2-closed-border bg-v2-closed-surface p-v2-12 text-v2-body-sm text-v2-closed"
    data-testid="photo-import-rejected"
  >
    <Archive class="mt-0.5 size-4 shrink-0" aria-hidden="true" />
    <span>{{ expires ? t("photoImport.review.rejectedUntil", { date: expires }) : t("photoImport.review.rejected") }}</span>
  </div>
</template>
