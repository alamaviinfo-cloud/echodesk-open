<script setup lang="ts">
import { computed } from "vue";
import type { PhotoImportLimits } from "~/types/photoImport";

/**
 * This month's spend against the organization's cap, today's pages and the fixed limits (all from the server).
 * `inline` (the glass design's one status line): the same terms as "label value" pairs in a wrapping line, no tiles.
 */
const props = defineProps<{ limits: PhotoImportLimits; inline?: boolean }>();
const { t } = useI18n();
const fmt = useFormat();

const capReached = computed(() => Number(props.limits.month_spend_usd) >= Number(props.limits.monthly_cap_usd));
const dayReached = computed(() => props.limits.pages_today >= props.limits.pages_per_day);
const items = computed(() => [
  {
    key: "month",
    label: t("photoImport.limits.month"),
    value: t("photoImport.limits.ofCap", { spent: fmt.money(props.limits.month_spend_usd, "USD"), cap: fmt.money(props.limits.monthly_cap_usd, "USD") }),
    warn: capReached.value,
  },
  {
    key: "today",
    label: t("photoImport.limits.today"),
    value: t("photoImport.limits.pagesOf", { n: fmt.number(props.limits.pages_today), max: fmt.number(props.limits.pages_per_day) }),
    warn: dayReached.value,
  },
  { key: "upload", label: t("photoImport.limits.upload"), value: t("photoImport.limits.uploadValue", { pages: props.limits.pages_per_upload, mb: props.limits.max_file_mb, total: props.limits.max_upload_mb }), warn: false },
  { key: "retention", label: t("photoImport.limits.retention"), value: t("photoImport.limits.retentionValue", { n: props.limits.retention_days }), warn: false },
]);
</script>

<template>
  <dl :class="inline ? 'flex flex-wrap gap-x-v2-16 gap-y-v2-4' : 'grid gap-v2-8 sm:grid-cols-2 lg:grid-cols-4'" data-testid="photo-import-limits">
    <div v-for="item in items" :key="item.key" :class="inline ? 'flex items-baseline gap-v2-4' : 'rounded-v2-md border border-v2-border p-v2-12'" :data-testid="`photo-import-limit-${item.key}`">
      <dt class="text-v2-caption text-v2-muted">{{ item.label }}</dt>
      <dd class="tabular-nums text-v2-body-sm font-v2-strong" :class="item.warn ? 'text-v2-problem' : 'text-v2-strong'">{{ item.value }}</dd>
    </div>
  </dl>
</template>
