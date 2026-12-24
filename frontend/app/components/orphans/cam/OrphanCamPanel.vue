<script setup lang="ts">
import { computed } from "vue";
import UiDrawer from "~/components/ui/Drawer.vue";
import OrphanCamPanelBody from "~/components/orphans/cam/OrphanCamPanelBody.vue";
import { usePanelRecord } from "~/composables/usePanelRecord";
import type { RecordPanel } from "~/composables/useRecordPanel";
import type { OrphanDetail } from "~/types/orphans";

/**
 * A child's file open beside its list (`/orphans?item=<id>`, `/orphans/waiting?item=<id>`; ↑/↓ through the rows on
 * screen, a bottom sheet on phones). Every open reads the file fresh, only for the file opened and in the organization
 * it was opened in. No photo, identity, health, document or protection read happens here.
 */
const props = defineProps<{ panel: RecordPanel }>();

const { t } = useI18n();
const api = useApi();
const charity = useCharity();

const charityId = computed(() => charity.current.value?.id ?? "");
const open = usePanelRecord<OrphanDetail>(props.panel, {
  load: (id) => api.get<OrphanDetail>(`/charities/${charityId.value}/orphans/${id}`),
  resolveError: (err) => api.resolveError(err),
  enabled: () => charity.hasPermission("orphans.program"),
});
const orphan = computed(() => open.record.value);
const title = computed(() => orphan.value?.full_name ?? t("orphans.title"));
</script>

<template>
  <UiDrawer :open="panel.isOpen.value" :title="title" width-class="sm:w-[520px]" :panel="panel" @close="panel.close()">
    <div class="custom-scrollbar flex-1 overflow-y-auto overscroll-contain px-v2-24 py-v2-16" data-testid="orphan-cam-panel">
      <UiSkeletonList v-if="open.state.value === 'loading'" variant="list" :rows="4" />
      <UiErrorState v-else-if="open.state.value === 'error'" compact :message="t('orphans.cam.loadError')" @retry="open.reload()" />
      <OrphanCamPanelBody v-else-if="orphan" :orphan="orphan" />
    </div>
    <div v-if="orphan" class="cam-panel-foot flex flex-wrap justify-end gap-v2-8">
      <NuxtLink :to="`/orphans/${orphan.id}`" class="cam-btn cam-btn--primary cam-btn--md inline-flex items-center gap-2" data-testid="orphan-cam-open">
        {{ t("orphans.cam.openFile") }}
      </NuxtLink>
    </div>
  </UiDrawer>
</template>
