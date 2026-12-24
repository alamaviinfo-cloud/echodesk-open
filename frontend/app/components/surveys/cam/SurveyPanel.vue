<script setup lang="ts">
import { computed } from "vue";
import UiDrawer from "~/components/ui/Drawer.vue";
import SurveyPanelBody from "~/components/surveys/cam/SurveyPanelBody.vue";
import { usePanelRecord } from "~/composables/usePanelRecord";
import type { RecordPanel } from "~/composables/useRecordPanel";
import { useSurveysApi } from "~/composables/useSurveysApi";
import type { SurveyListItem } from "~/types/surveys";
import { surveyListRow } from "~/utils/surveys/status";
import { anyText, uiSurveyLang } from "~/utils/surveys/text";

/**
 * The survey open beside Surveys (`/surveys?item=<id>`, ↑/↓ through the rows on screen, a bottom sheet on phones). A row already loaded is shown from the list; an `?item=` not on screen
 * is `GET …/surveys/{id}` (the list's own gate, `surveys.view`). Read only: "Fill in" for an open survey that
 * collects internally or in the field, and "Open survey".
 */
const props = defineProps<{ panel: RecordPanel; rows: readonly SurveyListItem[] }>();

const { t, locale } = useI18n();
const api = useSurveysApi();
const charity = useCharity();

const open = usePanelRecord<SurveyListItem>(props.panel, {
  load: async (id) => surveyListRow(await api.get(id)),
  listed: (id) => props.rows.find((row) => row.id === id),
  enabled: () => charity.hasPermission("surveys.view") || charity.hasPermission("surveys.manage"),
});
const title = computed(() => (open.record.value ? anyText(open.record.value.title, uiSurveyLang(locale.value), open.record.value.default_language) : t("surveys.title")));
const canFill = computed(() => {
  const s = open.record.value;
  return !!s && s.status === "open" && (s.internal_enabled || s.field_enabled);
});
</script>

<template>
  <UiDrawer :open="panel.isOpen.value" :title="title" width-class="sm:w-[480px]" :panel="panel" @close="panel.close()">
    <div class="custom-scrollbar flex-1 overflow-y-auto overscroll-contain px-v2-24 py-v2-16" data-testid="survey-panel">
      <UiSkeletonList v-if="open.state.value === 'loading'" variant="list" :rows="3" />
      <UiErrorState v-else-if="open.state.value === 'error'" compact :message="t('surveys.loadFailed')" @retry="open.reload()" />
      <SurveyPanelBody v-else-if="open.record.value" :survey="open.record.value" />
    </div>
    <div v-if="open.record.value" class="cam-panel-foot flex flex-wrap justify-end gap-v2-8">
      <NuxtLink v-if="canFill" :to="`/surveys/collect/${open.record.value.id}`" class="cam-btn cam-btn--outline cam-btn--md inline-flex items-center gap-2" data-testid="survey-panel-fill">
        {{ t("surveys.cam.fill") }}
      </NuxtLink>
      <NuxtLink :to="`/surveys/${open.record.value.id}`" class="cam-btn cam-btn--primary cam-btn--md inline-flex items-center gap-2" data-testid="survey-panel-open">
        {{ t("surveys.cam.open") }}
      </NuxtLink>
    </div>
  </UiDrawer>
</template>
