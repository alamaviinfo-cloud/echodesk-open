<script setup lang="ts">
import type { Beneficiary, BeneficiaryStatusLog, Distribution } from "~/types";
import BeneficiaryDistributionsCard from "~/components/beneficiaries/BeneficiaryDistributionsCard.vue";
import BeneficiaryFeedbackCard from "~/components/beneficiaries/BeneficiaryFeedbackCard.vue";
import RecordSurveyResponses from "~/components/surveys/RecordSurveyResponses.vue";
import HouseholdAssessmentsSection from "~/components/assessments/HouseholdAssessmentsSection.vue";
import BeneficiaryTimeline from "~/components/beneficiaries/BeneficiaryTimeline.vue";
import type { FieldSaver } from "~/composables/useRecordFieldSave";

/**
 * The panels of a beneficiary's page, one per tab (profile, distributions, feedback, history, surveys), for the person's page
 * (`components/people/PersonCard`), which calls the profile tab "Summary". The History tab is the one history: the status
 * timeline (`BeneficiaryTimeline`: status, aid and field changes) and the button that opens every field change (with undo).
 */
defineProps<{
  tab: string;
  charityId: string;
  beneficiary: Beneficiary;
  distributions: Distribution[];
  statusLog: BeneficiaryStatusLog[];
  canEdit: boolean;
  saveField?: FieldSaver;
}>();
const emit = defineEmits<{ changed: []; "distributions-changed": [] }>();
</script>

<template>
  <template v-if="tab === 'profile'">
    <RecordApplications class="mb-4" :charity-id="charityId" kind="beneficiary" :record-id="beneficiary.id" />
    <BeneficiaryProfileTab
      :charity-id="charityId"
      :beneficiary="beneficiary"
      :distributions="distributions"
      :can-edit="canEdit"
      :save-field="saveField"
    />
  </template>
  <BeneficiaryDistributionsCard
    v-else-if="tab === 'distributions'"
    :charity-id="charityId"
    :beneficiary-id="beneficiary.id"
    :can-edit="canEdit"
    @changed="emit('distributions-changed')"
  />
  <BeneficiaryFeedbackCard v-else-if="tab === 'feedback'" :charity-id="charityId" :beneficiary-id="beneficiary.id" :can-edit="canEdit" />
  <BeneficiaryTimeline
    v-else-if="tab === 'history'"
    :beneficiary="beneficiary"
    :status-log="statusLog"
    :distributions="distributions"
    @changed="emit('changed')"
  />
  <!-- Survey responses linked to the person; the page offers the tab only with the module and surveys.view. -->
  <RecordSurveyResponses v-else-if="tab === 'surveys'" kind="beneficiary" :record-id="beneficiary.id" />
  <!-- The household's needs assessments; the page offers the tab only with an assessments permission. -->
  <HouseholdAssessmentsSection v-else-if="tab === 'assessments' && beneficiary.household_id" :household-id="beneficiary.household_id" />
</template>
