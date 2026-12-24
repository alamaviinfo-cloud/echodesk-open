<script setup lang="ts">
import { PenLine } from "lucide-vue-next";
import type { AssessmentDetail } from "~/types/assessments";
import { SECTIONS } from "~/utils/assessments/choices";
import AssessmentRosterView from "~/components/assessments/AssessmentRosterView.vue";
import AssessmentSectionView from "~/components/assessments/AssessmentSectionView.vue";

/**
 * Every section of a saved version, read-only (a level this viewer may not see says "hidden"), with the signature and
 * the GPS point under the visit. A fragment: the caller decides the layout. Each section is an anchor of
 * the section index (`#assessment-section-<key>`).
 */
const props = defineProps<{ detail: AssessmentDetail; signatureLink: () => Promise<string | null> }>();
const emit = defineEmits<{ changed: [] }>();
const { t } = useI18n();
const fmt = useFormat();
</script>

<template>
  <UiSection
    v-for="section in SECTIONS"
    :key="section.key"
    :id="`assessment-section-${section.key}`"
    class="scroll-mt-v2-16"
    :title="t(`assessments.sections.${section.key}.title`)"
    :flush="section.key === 'visit'"
  >
    <AssessmentRosterView v-if="section.key === 'members'" :detail="detail" @changed="emit('changed')" />
    <AssessmentSectionView v-else :section="section" :detail="detail" />
    <p v-if="section.key === 'visit' && detail.consent_signature_url" class="mt-v2-12 text-sm">
      <PrivateFileLink :href="detail.consent_signature_url" :refresh="props.signatureLink"><PenLine class="me-v2-4 inline size-4" aria-hidden="true" />{{ t("assessments.detail.signature") }}</PrivateFileLink>
    </p>
    <p v-if="section.key === 'visit' && detail.latitude !== null && !detail.hidden.includes('sensitive')" class="mt-v2-12 text-sm tabular-nums" dir="ltr">
      {{ t("assessments.detail.gps") }}: {{ detail.latitude }}, {{ detail.longitude }}<template v-if="detail.gps_accuracy !== null"> (±{{ fmt.number(detail.gps_accuracy) }} m)</template>
    </p>
  </UiSection>
</template>
