<script setup lang="ts">
import { computed, ref } from "vue";
import { ShieldAlert } from "lucide-vue-next";
import type { ProtectionConcern } from "~/types/orphanWorkflow";
import { concernOrder } from "~/utils/orphanProtection";
import OrphanConcernCard from "~/components/orphans/OrphanConcernCard.vue";
import OrphanConcernModal, { type ConcernFile } from "~/components/orphans/OrphanConcernModal.vue";
import OrphanConcernCloseModal from "~/components/orphans/OrphanConcernCloseModal.vue";
import ProtectionCamPanel from "~/components/orphans/cam/ProtectionCamPanel.vue";
import ProtectionCamRows from "~/components/orphans/cam/ProtectionCamRows.vue";
import type { RecordPanel } from "~/composables/useRecordPanel";

// Protection records with their windows (new, edit, follow-up, close), highest risk first. Rendered only for
// `orphans.protection` holders by its parents (the officers' page, the file's "Koruma" tab). With `panel` (the glass design, the
// officers' page) the records are rows that open beside the list; the forms stay the same windows.
const props = defineProps<{ concerns: ProtectionConcern[]; file?: ConcernFile | null; emptyTitle: string; panel?: RecordPanel | null; live?: () => boolean }>();
const emit = defineEmits<{ changed: [concern: ProtectionConcern] }>();
const adding = defineModel<boolean>("adding", { default: false });

const editing = ref<ProtectionConcern | null>(null);
const acting = ref<{ concern: ProtectionConcern; mode: "close" | "followUp" } | null>(null);
const sorted = computed(() => [...props.concerns].sort(concernOrder));
const side = ref<InstanceType<typeof ProtectionCamPanel> | null>(null);

function saved(concern: ProtectionConcern) {
  adding.value = false;
  editing.value = null;
  acting.value = null;
  emit("changed", concern);
  if (props.panel?.id.value === concern.id) void side.value?.reload();
}
</script>

<template>
  <div class="space-y-v2-12">
    <template v-if="panel">
      <ProtectionCamRows :concerns="sorted" :panel="panel" :empty-title="emptyTitle" />
      <ProtectionCamPanel ref="side" :panel="panel" :live="live ?? (() => true)" @edit="editing = $event" @follow-up="acting = { concern: $event, mode: 'followUp' }" @close="acting = { concern: $event, mode: 'close' }" @changed="emit('changed', $event)" />
    </template>
    <EmptyState v-else-if="!sorted.length" bare :icon="ShieldAlert" :title="emptyTitle" data-testid="concerns-empty" />
    <OrphanConcernCard
      v-for="concern in (panel ? [] : sorted)"
      :key="concern.id"
      :concern="concern"
      @edit="editing = concern"
      @follow-up="acting = { concern, mode: 'followUp' }"
      @close="acting = { concern, mode: 'close' }"
      @changed="emit('changed', $event)"
    />
    <OrphanConcernModal :open="adding || !!editing" :concern="editing" :file="file ?? null" @saved="saved" @close="adding = false; editing = null" />
    <OrphanConcernCloseModal :concern="acting?.concern ?? null" :mode="acting?.mode ?? null" @saved="saved" @close="acting = null" />
  </div>
</template>
