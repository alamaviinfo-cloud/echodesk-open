<script setup lang="ts">
import type { BeneficiaryHousehold } from "~/types";
import HouseholdAssessmentsSection from "~/components/assessments/HouseholdAssessmentsSection.vue";
import HouseholdDeleteButton from "~/components/beneficiaries/HouseholdDeleteButton.vue";
import HouseholdFormFields from "~/components/beneficiaries/HouseholdFormFields.vue";
import { useConflictSave } from "~/composables/useConflictSave";
import { HOUSEHOLD_SENSITIVE_FIELDS, householdFormFrom, householdPayload } from "~/utils/beneficiaryForm";

const props = defineProps<{
  open: boolean;
  charityId: string;
  household: BeneficiaryHousehold;
}>();

const emit = defineEmits<{ close: []; saved: [household: BeneficiaryHousehold]; deleted: [household: BeneficiaryHousehold] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const conflict = useConflictSave();

const saving = ref(false);
const form = reactive(householdFormFrom(null));
// The version the form was opened with: the record page also saves fields in place, so a save made since asks first.
const openedVersion = ref<string | null>(null);

// Fields the server blanked for this role: the role can't change them (the server answers 403), so a PATCH never
// names them.
const fieldsHidden = computed(() => !!props.household.sensitive_hidden);

function withoutHidden(payload: Record<string, unknown>): Record<string, unknown> {
  if (!fieldsHidden.value) return payload;
  const hidden: readonly string[] = HOUSEHOLD_SENSITIVE_FIELDS;
  return Object.fromEntries(Object.entries(payload).filter(([key]) => !hidden.includes(key)));
}

watch(
  () => props.open,
  (open) => {
    if (!open) return;
    saving.value = false;
    Object.assign(form, householdFormFrom(props.household));
    openedVersion.value = props.household.updated_at ?? null;
  },
);

async function submit() {
  if (!form.head_name.trim()) return;
  saving.value = true;
  try {
    const payload = householdPayload(form);
    const base = `/charities/${props.charityId}/households`;
    const url = `${base}/${props.household.id}`;
    const outcome = await conflict.save(
      openedVersion.value,
      (headers) => api.patch<BeneficiaryHousehold>(url, withoutHidden(payload), headers),
      async () => {
        emit("saved", await api.get<BeneficiaryHousehold>(url));
        toast.success(t("conflictSave.reloaded"));
      },
    );
    if (outcome.status !== "saved") return;
    openedVersion.value = outcome.value.updated_at ?? null;
    emit("saved", outcome.value);
  } catch (e) {
    toast.error(api.resolveError(e));
  } finally {
    saving.value = false;
  }
}

</script>

<template>
  <UiModal
    :open="open"
    :title="t('beneficiaries.editHousehold')"
    @close="emit('close')"
  >
    <form class="space-y-3" @submit.prevent="submit">
      <HouseholdFormFields :form="form" :hidden-hint="fieldsHidden ? t('beneficiaries.hiddenKeepHint') : undefined" />
      <div class="flex flex-wrap justify-end gap-2 mt-5 pt-4 border-t">
        <HouseholdDeleteButton v-if="household" class="me-auto" :charity-id="charityId" :household="household" @deleted="emit('deleted', $event)" />
        <UiButton variant="outline" type="button" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
        <UiButton type="submit" :loading="saving" :disabled="!form.head_name.trim()">{{ t("common.save") }}</UiButton>
      </div>
    </form>
    <!-- The household's needs assessments (hidden without the module or an assessments permission). -->
    <HouseholdAssessmentsSection v-if="household" class="mt-5 border-t pt-4" :household-id="household.id" />
  </UiModal>
</template>
