<script setup lang="ts">
import { Undo2 } from "lucide-vue-next";
import UiDrawer from "~/components/ui/Drawer.vue";
import type { ChangeEntry, HistoryStep } from "~/types/history";
import type { RecordPanel } from "~/composables/useRecordPanel";
import type { useChangeHistory } from "~/composables/useChangeHistory";
import { usePanelRecord } from "~/composables/usePanelRecord";

/**
 * One step of the history beside the list (`?item=<step key>`). There is no single-entry endpoint, so the panel shows
 * only a step of the list read in its own organization (`loadedFor`); a switch closes it and waits for the new list.
 * Undo asks a named confirmation first (focus on Cancel) and is the server's own revert, as without the glass design.
 */
const props = defineProps<{ panel: RecordPanel; history: ReturnType<typeof useChangeHistory> }>();

const { t } = useI18n();
const charity = useCharity();

const find = (key: string) => props.history.steps.value.find((step) => step.key === key) ?? null;
const open = usePanelRecord<HistoryStep>(props.panel, {
  enabled: () => props.history.state.value === "ready" && props.history.loadedFor.value === (charity.current.value?.id ?? ""),
  listed: find,
  load: async (key) => {
    const found = find(key);
    if (!found) throw new Error("history.cam.gone");
    return found;
  },
});
// After an undo the list is read again: show the step as it is now (reverted marks), not the copy first opened.
const step = computed(() => (open.record.value ? find(open.record.value.key) ?? open.record.value : null));
const lone = computed(() => (step.value?.entries.length === 1 ? step.value.entries[0]! : null));
const title = computed(() => step.value?.entries[0]?.object_repr || t("history.title"));
const busy = computed(() => props.history.busyKey.value);

function undo(entry: ChangeEntry) {
  void props.history.revertEntry(entry, { ask: true });
}
</script>

<template>
  <UiDrawer :open="panel.isOpen.value" :title="title" width-class="sm:w-[600px]" :panel="panel" @close="panel.close()">
    <div class="custom-scrollbar flex-1 overflow-y-auto overscroll-contain px-v2-24 py-v2-16" data-testid="history-panel">
      <UiErrorState v-if="open.state.value === 'error'" compact :message="t('history.cam.gone')" @retry="open.reload()" />
      <div v-else-if="step" class="space-y-v2-16">
        <div v-if="!lone" class="space-y-v2-4">
          <HistoryEntryMeta :entry="step.entries[0]!" />
          <p class="text-v2-body-sm text-v2-muted">{{ t("history.stepCount", { n: step.entries.length }, step.entries.length) }}</p>
        </div>
        <ul class="divide-y divide-v2-border">
          <li v-for="entry in step.entries" :key="entry.id" class="py-v2-12 first:pt-0 last:pb-0">
            <HistoryEntryRow
              :entry="entry"
              :compact="!lone"
              show-root
              :hide-undo="!!lone"
              :busy="busy === entry.id"
              :disabled="!!busy"
              @revert="undo"
            />
          </li>
        </ul>
      </div>
      <UiSkeletonList v-else variant="list" :rows="3" />
    </div>
    <div v-if="step && (lone ? lone.can_revert : step.revertable.length > 1)" class="cam-panel-foot" data-testid="history-panel-foot">
      <UiButton
        v-if="lone"
        variant="outline"
        :loading="busy === lone.id"
        :disabled="!!busy"
        data-testid="history-panel-undo"
        @click="undo(lone)"
      >
        <Undo2 v-if="busy !== lone.id" class="size-4" aria-hidden="true" /> {{ t("history.undo") }}
      </UiButton>
      <UiButton
        v-else
        variant="outline"
        :loading="busy === step.requestId"
        :disabled="!!busy"
        data-testid="history-panel-undo-all"
        @click="history.revertStep(step)"
      >
        <Undo2 v-if="busy !== step.requestId" class="size-4" aria-hidden="true" /> {{ t("history.undoAll") }}
      </UiButton>
    </div>
  </UiDrawer>
</template>
