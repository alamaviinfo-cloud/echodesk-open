<script setup lang="ts">
import { computed } from "vue";
import UiDrawer from "~/components/ui/Drawer.vue";
import VolunteerPanelBody from "~/components/volunteers/cam/VolunteerPanelBody.vue";
import VolunteerPanelDecision from "~/components/volunteers/cam/VolunteerPanelDecision.vue";
import { usePanelRecord } from "~/composables/usePanelRecord";
import type { RecordPanel } from "~/composables/useRecordPanel";
import type { Volunteer } from "~/types";

/**
 * The volunteer open beside the list (`/volunteers?item=<id>`, up and down through the rows on screen, a bottom sheet on
 * phones), read only for the record the person opened, in the charity it was opened in. No identity papers or documents
 * here (they stay on the card's own tabs). Its one primary action opens the volunteer's card; a pending volunteer is
 * also decided here (`VolunteerPanelDecision`), after which the list reloads.
 */
const props = defineProps<{ panel: RecordPanel }>();
const emit = defineEmits<{ changed: [] }>();

const { t } = useI18n();
const api = useApi();
const charity = useCharity();

// The panel's own charity (the one its record key carries), never a prop that updates a render later.
const charityId = computed(() => charity.current.value?.id ?? "");
const open = usePanelRecord<Volunteer>(props.panel, {
  load: (id) => api.get<Volunteer>(`/charities/${charityId.value}/volunteers/${id}`),
  enabled: () => charity.hasPermission("volunteers.view"),
});
// Read again rather than adopt the answer: the panel's id is the URL's (`?item=`, maybe without dashes), the answer's is
// the server's, so `sync` could miss it.
function onDecided() {
  open.reload();
  emit("changed");
}
const title = computed(() => open.record.value?.full_name || t("volunteers.title"));
</script>

<template>
  <UiDrawer :open="panel.isOpen.value" :title="title" width-class="sm:w-[480px]" :panel="panel" @close="panel.close()">
    <div class="custom-scrollbar flex-1 overflow-y-auto overscroll-contain px-v2-24 py-v2-16" data-testid="volunteer-panel">
      <UiSkeletonList v-if="open.state.value === 'loading'" variant="list" :rows="3" />
      <UiErrorState v-else-if="open.state.value === 'error'" compact :message="t('volunteers.cam.panelLoadError')" @retry="open.reload()" />
      <VolunteerPanelBody v-else-if="open.record.value" :volunteer="open.record.value" />
    </div>
    <div v-if="open.record.value" class="cam-panel-foot flex flex-wrap justify-end gap-v2-8">
      <VolunteerPanelDecision :charity-id="charityId" :volunteer="open.record.value" class="me-auto" @changed="onDecided" />
      <NuxtLink :to="`/volunteers/${open.record.value.id}`" class="cam-btn cam-btn--primary cam-btn--md inline-flex items-center gap-2" data-testid="volunteer-panel-open">
        {{ t("volunteers.cam.open") }}
      </NuxtLink>
    </div>
  </UiDrawer>
</template>
