<script setup lang="ts">
import { PenLine, Plus, Printer, Trash2 } from "lucide-vue-next";
import type { Distribution } from "~/types";
import type { DataListColumn } from "~/utils/dataList";
import { toRef } from "vue";
import PrivateFileLink from "~/components/uploads/PrivateFileLink.vue";
import UiDataList from "~/components/ui/DataList.vue";
import UiSection from "~/components/ui/Section.vue";
import UiStatusBadge from "~/components/ui/StatusBadge.vue";
import BeneficiaryDistributionModal from "~/components/beneficiaries/BeneficiaryDistributionModal.vue";
import DistributionSignatureModal from "~/components/beneficiaries/DistributionSignatureModal.vue";
import { useBeneficiaryDistributions } from "~/composables/useBeneficiaryDistributions";
import { DISTRIBUTION_FAMILY } from "~/utils/statusFamilies";
import { familyOf } from "~/utils/status";
import { isLinkFresh } from "~/utils/privateFiles";
import { distributionSheetDocument, printDistributionSheet } from "~/utils/distributionSheet";

/**
 * The distributions tab of one person: list, filter, add, signature, printable sheet and delete. Value is shown per
 * row in its own currency, never summed.
 */
const props = defineProps<{ charityId: string; beneficiaryId: string; canEdit: boolean }>();
const emit = defineEmits<{ changed: [] }>();

const { t } = useI18n();
const fmt = useFormat();
const dialog = useConfirm();
const toast = useToast();
const charity = useCharity();
const { rows, total, loading, error, aidFilter, refresh, freshRow, remove } = useBeneficiaryDistributions(
  toRef(props, "charityId"),
  toRef(props, "beneficiaryId"),
);

const AID_TYPES = ["food_parcel", "cash", "winter_kit", "school_kit", "qurbani", "hygiene_kit", "medical", "voucher", "rent_support", "shelter", "other"];
const aidOptions = computed(() => AID_TYPES.map((a) => ({ value: a, label: t(`beneficiaries.aid_${a}`) })));
const canSign = computed(() => charity.hasAnyPermission("beneficiaries.distribute", "beneficiaries.edit"));
const showAdd = ref(false);
const signing = ref<Distribution | null>(null);

// A signature that cannot be shown as a picture (a PDF upload, an expired link) is named in words, never a broken icon.
const unviewable = ref(new Set<string>());
const recipientName = (d: Distribution) => d.beneficiary_name || d.household_code || "—";
const columns = computed<DataListColumn<Distribution>[]>(() => [
  { key: "aid", label: t("beneficiaries.aidType"), role: "primary", value: (d) => t(`beneficiaries.aid_${d.aid_type}`) },
  { key: "date", label: t("beneficiaries.date"), role: "secondary", value: (d) => fmt.date(d.distributed_at) },
  { key: "recipient", label: t("beneficiaries.recipient"), hideBelow: "xl", value: recipientName },
  { key: "quantity", label: t("beneficiaries.quantity"), numeric: true, align: "end", value: (d) => `${fmt.number(d.quantity)}${d.unit ? ` ${d.unit}` : ""}` },
  { key: "value", label: t("beneficiaries.value"), numeric: true, align: "end", hideBelow: "lg", value: (d) => (d.value ? fmt.money(d.value, d.currency_code || null) : null) },
  { key: "signature", label: t("beneficiaries.signature") },
  { key: "status", label: t("beneficiaries.status") },
]);

function changed() {
  void refresh();
  emit("changed");
}
function onAdded() {
  showAdd.value = false;
  changed();
}
function onSigned() {
  signing.value = null;
  void refresh();
}

async function signatureLink(id: string) {
  return (await freshRow(id))?.signature_url || null;
}

async function print(d: Distribution) {
  const w = window.open("", "_blank");
  if (!w) { toast.error(t("beneficiaries.popupBlocked")); return; }
  const row = d.signature_url && !isLinkFresh(d.signature_url) ? ((await freshRow(d.id)) ?? d) : d;
  const org = charity.current.value?.name || "";
  printDistributionSheet(w, distributionSheetDocument(row, { t, fmt, org, recipient: recipientName(row) }));
}

async function confirmRemove(d: Distribution) {
  if (!(await dialog.confirm({ message: t("beneficiaries.deleteDistributionConfirm"), danger: true, confirmText: t("common.delete") }))) return;
  if (await remove(d.id)) emit("changed");
}
</script>

<template>
  <UiSection :title="t('beneficiaries.distributions')" flush data-testid="beneficiary-distributions-v2">
    <template v-if="canEdit" #action>
      <UiButton variant="outline" size="sm" data-testid="distribution-add" @click="showAdd = true">
        <Plus class="size-4" /> {{ t("beneficiaries.addDistribution") }}
      </UiButton>
    </template>
    <div class="space-y-v2-12">
      <label class="block w-full sm:w-56">
        <span class="sr-only">{{ t("beneficiaries.aidType") }}</span>
        <UiSelect v-model="aidFilter" :options="aidOptions" :placeholder="t('beneficiaries.allAidTypes')" size="sm" />
      </label>
      <UiDataList
        :rows="rows"
        :columns="columns"
        row-key="id"
        :label="t('beneficiaries.distributions')"
        :loading="loading"
        :error="error"
        :filtered="!!aidFilter"
        :total="total"
        :empty-title="t('beneficiaries.noDistributions')"
        @retry="refresh"
        @clear-filters="aidFilter = ''"
      >
        <template #cell-signature="{ row }">
          <PrivateFileLink v-if="row.signature_url" :href="row.signature_url" :refresh="() => signatureLink(row.id)" class="inline-flex" data-testid="signature-link">
            <span v-if="unviewable.has(row.id)" class="text-v2-caption text-v2-brand-text underline" data-testid="signature-text">{{ t("beneficiaries.signedOpen") }}</span>
            <img v-else :src="row.signature_url" :alt="t('beneficiaries.signatureOf', { name: recipientName(row) })" class="inline-block h-7 rounded-v2-sm border border-v2-border bg-logo-surface" @error="unviewable = new Set(unviewable).add(row.id)">
          </PrivateFileLink>
          <span v-else class="text-v2-caption text-v2-waiting">{{ t("beneficiaries.unsigned") }}</span>
        </template>
        <template #cell-status="{ row }">
          <UiStatusBadge :family="familyOf(DISTRIBUTION_FAMILY, row.status)" :label="t(`beneficiaries.dst_${row.status}`)" />
        </template>
        <template #actions="{ row }">
          <span class="inline-flex whitespace-nowrap">
            <UiIconButton v-if="canSign" size="sm" :label="t('beneficiaries.captureSignature')" data-testid="distribution-sign" @click="signing = row"><PenLine class="size-4" /></UiIconButton>
            <UiIconButton size="sm" :label="t('beneficiaries.printSheet')" data-testid="distribution-print" @click="print(row)"><Printer class="size-4" /></UiIconButton>
            <UiIconButton v-if="canEdit" size="sm" variant="danger" :label="t('beneficiaries.deleteDistribution')" data-testid="distribution-delete" @click="confirmRemove(row)"><Trash2 class="size-4" /></UiIconButton>
          </span>
        </template>
      </UiDataList>
    </div>
    <BeneficiaryDistributionModal
      :open="showAdd"
      :charity-id="charityId"
      :beneficiary-id="beneficiaryId"
      :beneficiaries="[]"
      :households="[]"
      :aid-types="AID_TYPES"
      @close="showAdd = false"
      @saved="onAdded"
    />
    <DistributionSignatureModal :charity-id="charityId" :target="signing" :recipient="signing ? recipientName(signing) : ''" @close="signing = null" @saved="onSigned" />
  </UiSection>
</template>
