<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue";
import { Home } from "lucide-vue-next";
import type { BeneficiaryHousehold } from "~/types";
import FormPage from "~/components/FormPage.vue";
import HouseholdFormFields from "~/components/beneficiaries/HouseholdFormFields.vue";
import {
  HOUSEHOLD_SENSITIVE_FIELDS, applyDraft, draftOf, householdFormFrom, householdPayload,
} from "~/utils/beneficiaryForm";

/**
 * A new household as a full page: applicant, address and household
 * with the form's index, and a draft on this device that never holds the phone, address or income.
 */
const { t } = useI18n();
const api = useApi();
const toast = useToast();
const charity = useCharity();
const charityId = computed(() => charity.current.value?.id ?? null);
const canCreate = computed(() => charity.hasPermission("beneficiaries.create"));
const LIST = "/beneficiaries?tab=households";

const form = reactive(householdFormFrom(null));
const initial = JSON.stringify(form);
const dirty = computed(() => JSON.stringify(form) !== initial);
const draftValue = computed(() => draftOf(form, HOUSEHOLD_SENSITIVE_FIELDS));
const restoreDraft = (value: unknown) => void applyDraft(form, value, HOUSEHOLD_SENSITIVE_FIELDS);

const formPage = ref<InstanceType<typeof FormPage> | null>(null);
const saving = ref(false);
const headError = ref<string | undefined>();
// Warn late, reward early: the error leaves as soon as the name is written.
watch(() => form.head_name, (name) => {
  if (name.trim()) headError.value = undefined;
});

async function submit() {
  if (!form.head_name.trim()) return void (headError.value = t("beneficiaries.headRequired"));
  const startedIn = charityId.value;
  if (!startedIn) return;
  saving.value = true;
  try {
    await api.post<BeneficiaryHousehold>(`/charities/${startedIn}/households`, householdPayload(form));
    toast.success(t("beneficiaries.newPage.householdSaved"));
    if (charityId.value === startedIn) await formPage.value?.leave(LIST);
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <FormPage
    ref="formPage"
    :title="t('beneficiaries.newPage.householdTitle')"
    :description="t('beneficiaries.newPage.householdDescription')"
    :icon="Home"
    :back-to="LIST"
    :back-label="t('nav.beneficiaries')"
    :cancel-to="LIST"
    :submit-label="t('beneficiaries.newPage.saveHousehold')"
    :dirty="dirty"
    :busy="saving"
    :disabled="!canCreate"
    draft-key="household-new"
    :draft-value="draftValue"
    @submit="submit"
    @restore-draft="restoreDraft"
  >
    <HouseholdFormFields :form="form" :head-error="headError" />
  </FormPage>
</template>
