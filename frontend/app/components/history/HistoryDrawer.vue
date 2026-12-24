<script setup lang="ts">
import type { ChangeEntry, HistoryStep } from "~/types/history";

// A record's change history (incl. its parts, e.g. a household's members) in a slide-over.
const props = defineProps<{ open: boolean; rootModel: string; rootId: string; title?: string }>();

const emit = defineEmits<{ close: []; reverted: [] }>();

const { t } = useI18n();
const history = useChangeHistory(() =>
  props.open && props.rootId ? { root_model: props.rootModel, root_id: props.rootId } : null,
);

// Reopening refreshes quietly: the record may have changed since.
watch(
  () => [props.open, props.rootModel, props.rootId] as const,
  ([open], previous) => {
    const sameRecord = previous && previous[1] === props.rootModel && previous[2] === props.rootId;
    if (open) void history.load(!!sameRecord);
  },
  { immediate: true },
);

const heading = computed(() => (props.title ? t("history.drawerTitle", { name: props.title }) : t("history.title")));

// The page behind shows the record; it reloads after an undo.
async function revert(entry: ChangeEntry) {
  if (await history.revertEntry(entry)) emit("reverted");
}

async function revertStep(step: HistoryStep) {
  if (await history.revertStep(step)) emit("reverted");
}
</script>

<template>
  <UiDrawer :open="open" :title="heading" width-class="sm:w-[600px]" @close="emit('close')">
    <div class="custom-scrollbar flex-1 overflow-y-auto overscroll-contain px-5 py-4" data-testid="history-drawer">
      <HistoryStepList
        :steps="history.steps.value"
        :state="history.state.value"
        :error="history.error.value"
        :has-more="history.hasMore.value"
        :loading-more="history.loadingMore.value"
        :refreshing="history.refreshing.value"
        :busy-key="history.busyKey.value"
        :empty-title="t('history.empty.recordTitle')"
        :empty-hint="t('history.empty.recordHint')"
        :show-root="false"
        compact
        @retry="history.load()"
        @load-more="history.loadMore()"
        @revert="revert"
        @revert-step="revertStep"
      />
    </div>
  </UiDrawer>
</template>
