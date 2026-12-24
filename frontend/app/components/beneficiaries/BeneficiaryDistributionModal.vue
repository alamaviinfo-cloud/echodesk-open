<script setup lang="ts">
import { AlertTriangle, Check } from "lucide-vue-next";
import { todayIso } from "~/utils/date";
import { emptyAid } from "~/utils/quickAid";
import { useDistributionSave } from "~/composables/useDistributionSave";
import type { Beneficiary, BeneficiaryHousehold } from "~/types";

const props = defineProps<{
  open: boolean;
  charityId: string;
  /** Locks the recipient to this beneficiary (profile page). */
  beneficiaryId?: string | null;
  beneficiaries: Beneficiary[];
  households: BeneficiaryHousehold[];
  aidTypes: readonly string[];
}>();

/** saved: the distribution (and its signature) is stored; the list should refresh. */
const emit = defineEmits<{ close: []; saved: [] }>();

const { t } = useI18n();
const toast = useToast();
const charity = useCharity();

const sigPad = ref<{ getSignature: () => Promise<Blob | null>; clear: () => void } | null>(null);
const submitted = ref(false);
// Set once the record exists: a retry after a failed signature upload only uploads the signature (the same save
// path as the quick flow, `useDistributionSave`).
const createdId = ref<string | null>(null);
const saver = useDistributionSave(createdId);
const { saving, signatureError } = saver;
const currencyCode = computed(() => charity.current.value?.base_currency_code ?? null);

const recipient = reactive({ kind: "beneficiary" as "beneficiary" | "household", beneficiary_id: "", household_id: "" });
const aid = reactive(emptyAid());
const distributedAt = ref(todayIso());
const idVerified = ref(true);

const beneficiaryOptions = computed(() => props.beneficiaries.map((b) => ({ value: b.id, label: b.full_name })));
const householdOptions = computed(() => props.households.map((h) => ({ value: h.id, label: `${h.code} — ${h.head_name}` })));

const recipientError = computed(() => {
  if (props.beneficiaryId) return "";
  const picked = recipient.kind === "beneficiary" ? recipient.beneficiary_id : recipient.household_id;
  return picked ? "" : t("beneficiaries.recipientRequired");
});

watch(
  () => props.open,
  (open) => {
    if (!open) return;
    Object.assign(recipient, { kind: "beneficiary", beneficiary_id: props.beneficiaryId || "", household_id: "" });
    Object.assign(aid, emptyAid());
    distributedAt.value = todayIso();
    idVerified.value = true;
    createdId.value = null;
    submitted.value = false;
    signatureError.value = "";
  },
);

/** allowUnsigned: the user explicitly chose to record the hand-over without a signature. */
async function submit(allowUnsigned = false) {
  submitted.value = true;
  if (recipientError.value || saving.value) return;
  const blob = allowUnsigned ? null : ((await sigPad.value?.getSignature()) ?? null);
  const byPerson = !!props.beneficiaryId || recipient.kind === "beneficiary";
  const saved = await saver.save({
    beneficiaryId: props.beneficiaryId || (byPerson ? recipient.beneficiary_id : null),
    householdId: byPerson ? null : recipient.household_id,
    distributedAt: distributedAt.value,
    aid,
    idVerified: idVerified.value,
    currencyCode: currencyCode.value,
  }, blob, allowUnsigned);
  if (!saved) return;
  toast.success(t("beneficiaries.distributionSaved"));
  emit("saved");
}

function close() {
  // A record created before a failed signature upload still exists: show it.
  if (createdId.value) emit("saved");
  else emit("close");
}
</script>

<template>
  <UiModal :open="open" :title="t('beneficiaries.addDistribution')" @close="close">
    <form class="space-y-3" novalidate @submit.prevent="submit()">
      <p
        v-if="createdId"
        class="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900"
        role="status"
        data-testid="signature-retry-notice"
      >
        <AlertTriangle class="mt-0.5 size-4 shrink-0" aria-hidden="true" />
        {{ t("beneficiaries.signatureRetryNotice") }}
      </p>

      <fieldset :disabled="!!createdId" class="space-y-3">
        <template v-if="!beneficiaryId">
          <div class="flex gap-2" role="group" :aria-label="t('beneficiaries.recipient')">
            <button
              type="button"
              :aria-pressed="recipient.kind === 'beneficiary'"
              :class="['h-9 rounded-md border px-3 text-sm', recipient.kind === 'beneficiary' ? 'border-primary-200 bg-primary-100 text-primary-700' : 'border-slate-200 text-slate-600']"
              @click="recipient.kind = 'beneficiary'"
            >
              {{ t("beneficiaries.individual") }}
            </button>
            <button
              type="button"
              :aria-pressed="recipient.kind === 'household'"
              :class="['h-9 rounded-md border px-3 text-sm', recipient.kind === 'household' ? 'border-primary-200 bg-primary-100 text-primary-700' : 'border-slate-200 text-slate-600']"
              @click="recipient.kind = 'household'"
            >
              {{ t("beneficiaries.household") }}
            </button>
          </div>
          <UiFormField
            v-if="recipient.kind === 'beneficiary'"
            :label="t('beneficiaries.recipient')"
            required
            :error="submitted ? recipientError : ''"
          >
            <UiSelect v-model="recipient.beneficiary_id" :options="beneficiaryOptions" placeholder="—" data-testid="recipient-select" />
          </UiFormField>
          <UiFormField v-else :label="t('beneficiaries.household')" required :error="submitted ? recipientError : ''">
            <UiSelect v-model="recipient.household_id" :options="householdOptions" placeholder="—" />
          </UiFormField>
        </template>
        <BeneficiaryDistributionAidFields
          v-model:date="distributedAt"
          :form="aid"
          :aid-types="aidTypes"
          :currency-code="currencyCode"
        />
        <label class="flex items-center gap-2 text-sm"><input v-model="idVerified" type="checkbox" /> {{ t("beneficiaries.idVerified") }}</label>
      </fieldset>

      <div>
        <p class="mb-1.5 text-sm font-medium">{{ t("beneficiaries.signature") }}</p>
        <BeneficiarySignaturePad ref="sigPad" :error="signatureError" @change="signatureError = ''" />
      </div>

      <div class="mt-5 flex flex-wrap justify-end gap-2 border-t pt-4">
        <UiButton variant="outline" type="button" @click="close">{{ t("common.cancel") }}</UiButton>
        <UiButton
          v-if="signatureError && !createdId"
          variant="ghost"
          type="button"
          :disabled="saving"
          data-testid="save-unsigned"
          @click="submit(true)"
        >
          {{ t("beneficiaries.saveWithoutSignature") }}
        </UiButton>
        <UiButton type="submit" :loading="saving" data-testid="save-distribution">
          <Check v-if="!saving" class="size-3.5" />
          {{ saving ? t("common.saving") : createdId ? t("beneficiaries.retrySignatureUpload") : t("beneficiaries.saveDistribution") }}
        </UiButton>
      </div>
    </form>
  </UiModal>
</template>
