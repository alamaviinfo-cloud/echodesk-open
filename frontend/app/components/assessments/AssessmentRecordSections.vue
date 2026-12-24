<script setup lang="ts">
import { computed } from "vue";
import type { AssessmentDetail } from "~/types/assessments";
import { SECTIONS } from "~/utils/assessments/choices";
import AssessmentRecordSectionList from "~/components/assessments/AssessmentRecordSectionList.vue";
import AssessmentVersions from "~/components/assessments/AssessmentVersions.vue";
import AssessmentCamSectionIndex from "~/components/assessments/cam/AssessmentCamSectionIndex.vue";

/**
 * The body of a saved version: its sections and its versions. The section index sits beside the sections (sticky
 * from `lg`) and the versions in a rail on the right from `xl`.
 */
const props = defineProps<{ detail: AssessmentDetail; signatureLink: () => Promise<string | null> }>();
const emit = defineEmits<{ changed: [] }>();
const { t } = useI18n();
const index = computed(() => SECTIONS.map((section) => ({ key: section.key, label: t(`assessments.sections.${section.key}.title`) })));
</script>

<template>
  <div class="mt-v2-24 grid gap-v2-24 lg:grid-cols-[14rem_minmax(0,1fr)] xl:grid-cols-[14rem_minmax(0,1fr)_16rem]">
    <AssessmentCamSectionIndex :items="index" :label="t('assessments.cam.sectionIndex')" class="self-start" />
    <div class="min-w-0 space-y-v2-24">
      <AssessmentRecordSectionList :detail="detail" :signature-link="props.signatureLink" @changed="emit('changed')" />
    </div>
    <UiSection v-if="detail.versions?.length" :title="t('assessments.detail.versions')" class="self-start lg:col-start-2 xl:border-t-0 xl:pt-0 xl:sticky xl:top-v2-16 xl:col-start-3 xl:row-start-1" data-testid="assessment-cam-versions">
      <AssessmentVersions :versions="detail.versions" :current-id="detail.id" />
    </UiSection>
  </div>
</template>
