<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue";
import { AlertTriangle, HandHeart } from "lucide-vue-next";
import type { Beneficiary, BeneficiaryHousehold } from "~/types";
import FormPage from "~/components/FormPage.vue";
import BeneficiaryFormFields from "~/components/beneficiaries/BeneficiaryFormFields.vue";
import BeneficiaryDuplicateNote from "~/components/beneficiaries/BeneficiaryDuplicateNote.vue";
import { useBeneficiaryDuplicate } from "~/composables/useBeneficiaryDuplicate";
import { useBeneficiaryNameMatch } from "~/composables/useBeneficiaryNameMatch";
import { camAnnounce } from "~/composables/useCamEcho";
import {
  BENEFICIARY_SENSITIVE_FIELDS, applyDraft, beneficiaryFormFrom, beneficiaryPayload, draftOf,
} from "~/utils/beneficiaryForm";

/**
 * A new person as a full page: three sections with the form's index, the checks for someone already registered (same
 * phone, ID number or full name), and a draft on this device that never holds the ID number, phone, vulnerability or
 * notes.
 */
const { t } = useI18n();
const api = useApi();
const toast = useToast();
const charity = useCharity();
const charityId = computed(() => charity.current.value?.id ?? null);
const canCreate = computed(() => charity.hasPermission("beneficiaries.create"));

const form = reactive(beneficiaryFormFrom(null));
const initial = JSON.stringify(form);
const dirty = computed(() => JSON.stringify(form) !== initial);
const draftValue = computed(() => draftOf(form, BENEFICIARY_SENSITIVE_FIELDS));
const restoreDraft = (value: unknown) => void applyDraft(form, value, BENEFICIARY_SENSITIVE_FIELDS);

const households = ref<BeneficiaryHousehold[]>([]);
const { duplicate } = useBeneficiaryDuplicate(form, () => charityId.value);
// The same full name as an existing record is a soft hint with a link to it; saving stays allowed.
const nameMatch = useBeneficiaryNameMatch({
  charityId: () => charityId.value ?? "",
  firstName: () => form.first_name,
  lastName: () => form.last_name,
  enabled: () => !!charityId.value && charity.hasPermission("beneficiaries.view"),
});
/** The name hint, unless the phone / ID check already names the same person. */
const sameName = computed(() => (nameMatch.match.value && nameMatch.match.value.id !== duplicate.value?.id ? nameMatch.match.value : null));

const formPage = ref<InstanceType<typeof FormPage> | null>(null);
const saving = ref(false);
const nameError = ref<string | undefined>();
// Warn late, reward early: the error leaves as soon as the name is written.
watch(() => form.first_name, (name) => {
  if (name.trim()) nameError.value = undefined;
});

// The household picker lists the organization's households; a switch of organization loads its own.
watch(charityId, async (id) => {
  households.value = [];
  form.household_id = "";
  if (!id) return;
  try {
    households.value = (await api.get<{ results: BeneficiaryHousehold[] }>(`/charities/${id}/households?limit=200`)).results;
  } catch { /* the picker stays empty; the person can still be saved without a household */ }
}, { immediate: true });

const openExisting = (id: string) => navigateTo(`/beneficiaries/${id}`);

async function submit() {
  if (!form.first_name.trim()) return void (nameError.value = t("beneficiaries.nameRequired"));
  const startedIn = charityId.value;
  if (!startedIn) return;
  saving.value = true;
  try {
    const saved = await api.post<Beneficiary>(`/charities/${startedIn}/beneficiaries`, beneficiaryPayload(form));
    toast.success(t("beneficiaries.saved"));
    if (charityId.value !== startedIn) return;
    camAnnounce(saved.id);
    await formPage.value?.leave(`/beneficiaries/${saved.id}`);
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
    :title="t('beneficiaries.newPage.individualTitle')"
    :description="t('beneficiaries.newPage.individualDescription')"
    :icon="HandHeart"
    back-to="/beneficiaries"
    :back-label="t('nav.beneficiaries')"
    cancel-to="/beneficiaries"
    :submit-label="t('beneficiaries.newPage.saveIndividual')"
    :dirty="dirty"
    :busy="saving"
    :disabled="!canCreate"
    draft-key="beneficiary-new"
    :draft-value="draftValue"
    @submit="submit"
    @restore-draft="restoreDraft"
  >
    <BeneficiaryFormFields :form="form" :households="households" :name-error="nameError">
      <template #same-name>
        <div
          v-if="sameName"
          role="status"
          data-testid="beneficiary-same-name"
          class="flex flex-wrap items-center sm:col-span-2 gap-v2-8 rounded-v2-md border border-v2-waiting-border bg-v2-waiting-surface px-v2-12 py-v2-8 text-v2-body-sm text-v2-waiting"
        >
          <AlertTriangle class="size-4 shrink-0" />
          <span class="flex-1 min-w-[12rem]">{{ t("beneficiaries.sameNameFound", { name: sameName.full_name }) }}</span>
          <NuxtLink :to="`/beneficiaries/${sameName.id}`" target="_blank" class="font-medium underline underline-offset-2" data-testid="beneficiary-same-name-open">
            {{ t("beneficiaries.openRecord") }}
          </NuxtLink>
        </div>
      </template>
      <template #duplicate>
        <BeneficiaryDuplicateNote v-if="duplicate" :duplicate="duplicate">
          <UiButton variant="outline" size="sm" data-testid="beneficiary-duplicate-open" @click="openExisting(duplicate.id)">
            {{ t("beneficiaries.newPage.openExisting") }}
          </UiButton>
        </BeneficiaryDuplicateNote>
      </template>
    </BeneficiaryFormFields>
  </FormPage>
</template>
