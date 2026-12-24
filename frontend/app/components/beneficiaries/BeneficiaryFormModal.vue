<script setup lang="ts">
import { useId } from "vue";
import type { Beneficiary } from "~/types";
import { useConflictSave } from "~/composables/useConflictSave";
import { BENEFICIARY_SENSITIVE_FIELDS, beneficiaryFormFrom, beneficiaryPayload } from "~/utils/beneficiaryForm";
import BeneficiaryFormFields from "~/components/beneficiaries/BeneficiaryFormFields.vue";

/**
 * Editing a person from their record page. A new one is the full page `/beneficiaries/new`; both draw
 * `BeneficiaryFormFields`.
 */
const props = defineProps<{
  open: boolean;
  charityId: string;
  beneficiary: Beneficiary;
}>();

const emit = defineEmits<{ close: []; saved: [beneficiary: Beneficiary] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const conflict = useConflictSave();
/** The version of the beneficiary the form was opened with. */
const openedVersion = ref<string | null>(null);

const saving = ref(false);
const form = reactive(beneficiaryFormFrom(null));

// The server blanked these for this role and refuses a change to them (403): the fields are locked and never sent.
const sensitiveHidden = computed(() => !!props.beneficiary.sensitive_hidden);
const hiddenHint = computed(() => (sensitiveHidden.value ? t("beneficiaries.hiddenKeepHint") : undefined));

const formId = `beneficiary-form-${useId()}`;

watch(
  () => props.open,
  (open) => {
    if (!open) return;
    saving.value = false;
    Object.assign(form, beneficiaryFormFrom(props.beneficiary));
    openedVersion.value = props.beneficiary.updated_at ?? null;
    initialPayload = beneficiaryPayload(form);
  },
);

// Snapshot of what the form showed on open; edits send only the fields the
// user actually changed so nothing the form doesn't fully round-trip is wiped.
let initialPayload: Record<string, unknown> = {};

function changedFields(next: Record<string, unknown>): Record<string, unknown> {
  const hidden: readonly string[] = sensitiveHidden.value ? BENEFICIARY_SENSITIVE_FIELDS : [];
  return Object.fromEntries(Object.entries(next).filter(([k, v]) => initialPayload[k] !== v && !hidden.includes(k)));
}

async function submit() {
  if (!form.first_name.trim()) return;
  saving.value = true;
  try {
    const full = beneficiaryPayload(form);
    // Status changes go through the transition modal so they land in the audit log.
    const payload = changedFields({ ...full, status: initialPayload.status });
    const url = `/charities/${props.charityId}/beneficiaries/${props.beneficiary.id}`;
    // Sent with the version this form was opened with; a newer save by someone else asks first.
    const outcome = await conflict.save(
      openedVersion.value,
      (headers) => api.patch<Beneficiary>(url, payload, headers),
      async () => {
        emit("saved", await api.get<Beneficiary>(url));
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
    :title="t('beneficiaries.editIndividual')"
    @close="emit('close')"
  >
    <form :id="formId" class="space-y-3" @submit.prevent="submit">
      <BeneficiaryFormFields :form="form" :households="[]" is-edit :hidden-hint="hiddenHint" />
    </form>
    <!-- Save stays in view at the panel's foot however long the form is. -->
    <template #footer>
      <UiButton variant="outline" type="button" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
      <UiButton type="submit" :form="formId" :loading="saving" :disabled="!form.first_name.trim()" data-testid="beneficiary-save">{{ t("common.save") }}</UiButton>
    </template>
  </UiModal>
</template>
