<script setup lang="ts">
import { computed } from "vue";
import UiDrawer from "~/components/ui/Drawer.vue";
import OrphanConcernCard from "~/components/orphans/OrphanConcernCard.vue";
import { useOrphanProtection } from "~/composables/useOrphanProtection";
import { usePanelRecord } from "~/composables/usePanelRecord";
import type { RecordPanel } from "~/composables/useRecordPanel";
import type { ProtectionConcern } from "~/types/orphanWorkflow";

/**
 * A protection record open beside the officers' list (`/orphans/protection?item=<id>`, ↑/↓ through the rows on
 * screen). Only for `orphans.protection` holders (the gate is checked before any
 * read, so nobody else ever asks). Every open reads `GET …/protection/{id}` fresh, only for the record the person
 * opened or stepped to (each read is written to the protection access log), in the charity it was opened in. The
 * body is the record's own card with its follow-ups; its buttons open the list's forms.
 */
const props = defineProps<{ panel: RecordPanel; live: () => boolean }>();
const emit = defineEmits<{ edit: [c: ProtectionConcern]; followUp: [c: ProtectionConcern]; close: [c: ProtectionConcern]; changed: [c: ProtectionConcern] }>();

const { t } = useI18n();
const api = useApi();
const charity = useCharity();
const protection = useOrphanProtection();
const open = usePanelRecord<ProtectionConcern>(props.panel, {
  load: (id) => protection.get(id),
  resolveError: (err) => api.resolveError(err),
  enabled: () => protection.allowed() && !!charity.current.value?.id && props.live(),
});
const concern = computed(() => open.record.value);
const title = computed(() => {
  const c = concern.value;
  if (!c) return t("orphans.protection.title");
  const kind = c.concern_type ? t(`orphans.protection.types.${c.concern_type}`) : t("orphans.protection.statuses.draft");
  return c.orphan ? `${kind} · ${c.orphan.file_number}` : kind;
});
function changed(c: ProtectionConcern) {
  emit("changed", c);
  void open.reload();
}
defineExpose({ reload: () => open.reload() });
</script>

<template>
  <UiDrawer :open="panel.isOpen.value" :title="title" width-class="sm:w-[520px]" :panel="panel" @close="panel.close()">
    <div class="custom-scrollbar flex-1 overflow-y-auto overscroll-contain px-v2-24 py-v2-16" data-testid="protection-cam-panel">
      <UiSkeletonList v-if="open.state.value === 'loading'" variant="list" :rows="4" />
      <UiErrorState v-else-if="open.state.value === 'error'" compact :message="t('orphans.cam.concernLoadError')" @retry="open.reload()" />
      <OrphanConcernCard
        v-else-if="concern"
        :concern="concern"
        :follow-ups="concern.follow_ups ?? []"
        @edit="emit('edit', concern)"
        @follow-up="emit('followUp', concern)"
        @close="emit('close', concern)"
        @changed="changed"
      />
    </div>
  </UiDrawer>
</template>
