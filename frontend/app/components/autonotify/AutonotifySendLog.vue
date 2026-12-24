<script setup lang="ts">
import { ChevronLeft, ChevronRight } from "lucide-vue-next";
import type { AutoNotifyLogFilters, AutoNotifyLogRow, AutoNotifyRule, AutoNotifySendStatus } from "~/types/autonotify";
import type { DataListColumn } from "~/utils/dataList";
import type { FilterDef, FilterModel } from "~/utils/filterBar";
import { SEND_STATUSES, STATUS_FAMILY, shownStatus } from "~/utils/autonotify";
import { useAutoNotifyApi, useAutoNotifyLog } from "~/composables/useAutoNotify";
import { useAutoNotifyWords } from "~/composables/useAutoNotifyWords";

/**
 * What the automatic e-mails did, newest first: when, which rule, for which record and person, and the outcome in
 * plain words (sent, waiting for the quiet hours, not sent because the person opted out…). Names come only when
 * the server gives them (the viewer may see that record); addresses never.
 */
const props = defineProps<{ charityId: string; module?: string; fixed?: AutoNotifyLogFilters }>();

const { t } = useI18n();
const fmt = useFormat();
const words = useAutoNotifyWords();
const log = useAutoNotifyLog(props.charityId, props.fixed ?? {});
const rules = ref<AutoNotifyRule[]>([]);
const model = ref<FilterModel>({});

const filters = computed<FilterDef[]>(() => [
  ...(rules.value.length
    ? [{ type: "select" as const, key: "rule_key", label: t("autonotify.ui.log.rule"), options: rules.value.map((rule) => ({ value: rule.key, label: words.ruleLabel(rule) })) }]
    : []),
  { type: "select", key: "status", label: t("autonotify.ui.log.status"), options: SEND_STATUSES.map((status) => ({ value: status, label: t(`autonotify.ui.status.${status}`) })) },
  { type: "dateRange", label: t("autonotify.ui.log.dates"), fromKey: "from", toKey: "to" },
]);

const columns = computed<DataListColumn<AutoNotifyLogRow>[]>(() => [
  { key: "created_at", label: t("autonotify.ui.log.when"), role: "secondary", value: (row) => fmt.dateTime(row.created_at) },
  { key: "rule", label: t("autonotify.ui.log.rule"), role: "primary", value: (row) => words.ruleLabel({ key: row.rule_key, label_key: row.rule_label_key ?? "" }) },
  { key: "record", label: t("autonotify.ui.log.record"), value: (row) => row.record_label ?? "" },
  { key: "person", label: t("autonotify.ui.log.person"), value: (row) => row.recipient_name ?? "" },
  { key: "channel", label: t("autonotify.ui.log.channel"), hideBelow: "lg", value: (row) => t(`autonotify.ui.channels.${row.channel}`) },
  { key: "status", label: t("autonotify.ui.log.status") },
]);

function apply(next: FilterModel) {
  model.value = next;
  const text = (key: string) => (typeof next[key] === "string" ? (next[key] as string) : undefined);
  void log.setFilters({ rule_key: text("rule_key"), status: text("status") as AutoNotifySendStatus | undefined, from: text("from"), to: text("to") });
}

onMounted(async () => {
  void log.load(1);
  try {
    rules.value = await useAutoNotifyApi(props.charityId).listRules({ module: props.module, recordKind: props.fixed?.record_kind });
  } catch {
    rules.value = []; // the rule filter is a convenience: the log still works without it
  }
});
</script>

<template>
  <div class="space-y-v2-16" data-testid="autonotify-log">
    <UiFilterBar :model-value="model" :filters="filters" :search="false" @update:model-value="apply" />
    <UiDataList
      :rows="log.rows.value"
      :columns="columns"
      row-key="id"
      :label="t('autonotify.ui.log.title')"
      :loading="log.state.value === 'loading'"
      :error="log.state.value === 'error' ? log.error.value : null"
      :filtered="Object.keys(model).length > 0"
      :empty-title="t('autonotify.ui.log.empty')"
      :empty-description="t('autonotify.ui.log.emptyHint')"
      @retry="log.load()"
      @clear-filters="apply({})"
    >
      <template #cell-status="{ row }">
        <span class="inline-flex flex-col items-start gap-v2-4">
          <UiStatusBadge :family="STATUS_FAMILY[shownStatus(row)]" :label="words.statusLabel(row)" />
          <span v-if="row.reason" class="text-v2-caption text-v2-muted" data-testid="autonotify-log-reason">{{ words.reasonLabel(row.reason) }}</span>
        </span>
      </template>
    </UiDataList>
    <nav v-if="log.pages() > 1" class="flex items-center justify-end gap-v2-8" :aria-label="t('autonotify.ui.log.pages')">
      <UiIconButton :label="t('autonotify.ui.log.previous')" variant="outline" :disabled="log.page.value <= 1" data-testid="autonotify-log-prev" @click="log.load(log.page.value - 1)">
        <ChevronLeft class="size-4 rtl:-scale-x-100" />
      </UiIconButton>
      <span class="text-v2-body-sm text-v2-text" aria-live="polite">{{ t("autonotify.ui.log.pageOf", { page: log.page.value, pages: log.pages() }) }}</span>
      <UiIconButton :label="t('autonotify.ui.log.next')" variant="outline" :disabled="log.page.value >= log.pages()" data-testid="autonotify-log-next" @click="log.load(log.page.value + 1)">
        <ChevronRight class="size-4 rtl:-scale-x-100" />
      </UiIconButton>
    </nav>
  </div>
</template>
