<script setup lang="ts">
import { computed, onMounted, watch } from "vue";
import { ClipboardPen, WifiOff } from "lucide-vue-next";
import SurveyCollectCard from "~/components/surveys/SurveyCollectCard.vue";
import SurveyQueuePanel from "~/components/surveys/SurveyQueuePanel.vue";
import { useOnlineStatus } from "~/composables/useOnlineStatus";
import { useSurveyCollect } from "~/composables/useSurveyCollect";
import type { QueuedResponse } from "~/utils/surveys/surveyDb";

// Fill surveys (enumerators and internal respondents): my open surveys and this device's unsent responses.
definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const dialog = useConfirm();
const charity = useCharity();
const { collector, ready } = useSurveyCollect();
const online = useOnlineStatus();
usePageTitle(computed(() => t("surveys.collect.title")));

const surveys = computed(() => collector.value?.surveys.value ?? []);
const entries = computed(() => collector.value?.entries.value ?? []);
const status = computed(() => collector.value?.status.value ?? "loading");
const canManage = computed(() => charity.hasPermission("surveys.manage"));

async function load() {
  const active = await ready();
  if (!active) return;
  await active.refresh();
  if (active.pending.value.length) void active.sync();
}
onMounted(load);
watch(() => charity.current.value?.id, (id, before) => id && before && id !== before && void load());
usePageRefresh(load);

async function remove(entry: QueuedResponse) {
  const ok = await dialog.confirm({ message: t("surveys.collect.removeConfirm"), danger: true, confirmText: t("surveys.collect.remove") });
  if (ok) await collector.value?.remove(entry.client_uuid);
}

function edit(entry: QueuedResponse) {
  return navigateTo({ path: `/surveys/collect/${entry.survey_id}`, query: { edit: entry.client_uuid } });
}
</script>

<template>
  <div class="mx-auto max-w-lg space-y-5">
    <PageHeader :title="t('surveys.collect.title')" :description="t('surveys.collect.subtitle')" :icon="ClipboardPen" :back-to="canManage ? '/surveys' : undefined" />

    <p v-if="collector?.fromCache.value || !online" class="flex items-start gap-2 rounded-lg border border-border bg-surface-muted px-3 py-2 text-sm" role="status" data-testid="survey-offline">
      <WifiOff class="mt-0.5 size-4 shrink-0" aria-hidden="true" /> {{ t("surveys.collect.offline") }}
    </p>

    <SurveyQueuePanel
      v-if="collector && entries.length"
      :entries="entries"
      :persistent="collector.persistent.value"
      :syncing="collector.syncing.value"
      :online="online"
      :last-error="collector.lastError.value"
      @send="collector.sync(true)"
      @edit="edit"
      @remove="remove"
    />

    <section class="space-y-3" aria-labelledby="survey-mine-title">
      <h2 id="survey-mine-title" class="text-base font-semibold">{{ t("surveys.collect.mine") }}</h2>
      <UiSkeletonList v-if="status === 'loading' || status === 'idle'" :rows="3" />
      <UiErrorState v-else-if="status === 'error'" compact :message="t('surveys.collect.loadFailed')" @retry="load" />
      <EmptyState v-else-if="!surveys.length" bare :icon="ClipboardPen" :title="t('surveys.collect.empty')" :description="t('surveys.collect.emptyHint')" />
      <ul v-else class="space-y-2">
        <SurveyCollectCard v-for="survey in surveys" :key="survey.id" :survey="survey" />
      </ul>
    </section>
  </div>
</template>
