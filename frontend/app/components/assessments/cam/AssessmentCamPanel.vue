<script setup lang="ts">
import { computed } from "vue";
import UiDrawer from "~/components/ui/Drawer.vue";
import AssessmentCamPanelBody from "~/components/assessments/cam/AssessmentCamPanelBody.vue";
import { useAssessmentsApi } from "~/composables/useAssessmentsApi";
import { usePanelRecord } from "~/composables/usePanelRecord";
import type { RecordPanel } from "~/composables/useRecordPanel";
import type { AssessmentDetail } from "~/types/assessments";

/**
 * A household assessment open beside the list (`/assessments?item=<id>`, ↑/↓ through the rows on screen, a bottom
 * sheet on phones). Every open reads `GET …/assessments/{id}` fresh (no
 * `listed`): which sections are withheld (`hidden`) is the server's answer for this version and role. The URL is built
 * from the open charity at call time (`useAssessmentsApi`), the same source as the panel's record key. No field values
 * and no document number here: those stay on the full record ("Open the full record").
 */
const props = defineProps<{ panel: RecordPanel }>();

const { t } = useI18n();
const charity = useCharity();
const assessments = useAssessmentsApi();
const VIEW = ["assessments.view", "assessments.collect", "assessments.manage"];
const open = usePanelRecord<AssessmentDetail>(props.panel, {
  load: (id) => assessments.get(id),
  resolveError: (err) => assessments.resolveError(err),
  enabled: () => VIEW.some((p) => charity.hasPermission(p)),
});
const record = computed(() => open.record.value);
</script>

<template>
  <UiDrawer
    :open="panel.isOpen.value"
    :title="record ? `${record.code} · v${record.version}` : t('assessments.title')"
    width-class="sm:w-[560px]"
    :panel="panel"
    @close="panel.close()"
  >
    <div class="custom-scrollbar flex-1 overflow-y-auto overscroll-contain px-v2-24 py-v2-16" data-testid="assessment-cam-panel">
      <UiSkeletonList v-if="open.state.value === 'loading'" variant="list" :rows="4" />
      <UiErrorState v-else-if="open.state.value === 'error'" compact :message="t('assessments.cam.loadError')" @retry="open.reload()" />
      <AssessmentCamPanelBody v-else-if="record" :detail="record" />
    </div>
    <div v-if="record" class="cam-panel-foot flex flex-wrap justify-end gap-v2-8">
      <NuxtLink :to="`/assessments/${record.id}`" class="cam-btn cam-btn--primary cam-btn--md inline-flex items-center gap-2" data-testid="assessment-cam-open">
        {{ t("assessments.cam.openRecord") }}
      </NuxtLink>
    </div>
  </UiDrawer>
</template>
