<script setup lang="ts">
import { Check, Package, PenLine, Plus, Printer, Trash2 } from "lucide-vue-next";
import type { Beneficiary, BeneficiaryHousehold, Distribution } from "~/types";
import PrivateFileLink from "~/components/uploads/PrivateFileLink.vue";
import BeneficiaryDistributionRowMenu from "~/components/beneficiaries/BeneficiaryDistributionRowMenu.vue";
import { isLinkFresh, noteLinkSeen } from "~/utils/privateFiles";
import { distributionSheetDocument, printDistributionSheet } from "~/utils/distributionSheet";

/**
 * `compact` (the beneficiary's side panel, narrow): aid type, quantity, date and status only; a row's signature,
 * print and delete move behind one "⋯".
 */
const props = defineProps<{ charityId: string; beneficiaryId?: string | null; canEdit: boolean; compact?: boolean }>();

/** A distribution was added or removed. */

const { t } = useI18n();
const fmt = useFormat();
const dialog = useConfirm();
const api = useApi();
const toast = useToast();
const charity = useCharity();

const base = computed(() => `/charities/${props.charityId}`);
const canSign = computed(() => charity.hasAnyPermission("beneficiaries.distribute", "beneficiaries.edit"));
const AID_TYPES = ["food_parcel", "cash", "winter_kit", "school_kit", "qurbani", "hygiene_kit", "medical", "voucher", "rent_support", "shelter", "other"];

const distributions = ref<Distribution[]>([]);
const beneficiaries = ref<Beneficiary[]>([]);
const households = ref<BeneficiaryHousehold[]>([]);
const loading = ref(true);
const refreshing = ref(false);
const loadFailed = ref(false);
const aidFilter = ref("");

// One person's distributions never need the recipient column.
const showRecipient = computed(() => !props.beneficiaryId);
/** Narrow side panel: tighter cells so the row "⋯" fits at 390 px without a sideways scroll. */
const pad = computed(() => (props.compact ? "px-2" : "px-3"));
const aidOptions = computed(() => AID_TYPES.map((a) => ({ value: a, label: t(`beneficiaries.aid_${a}`) })));

async function refresh() {
  refreshing.value = !loading.value;
  try {
    const dp = new URLSearchParams();
    if (props.beneficiaryId) dp.set("beneficiary_id", props.beneficiaryId);
    if (aidFilter.value) dp.set("aid_type", aidFilter.value);
    // The recipient pickers are not needed when locked to a single beneficiary.
    const lists = props.beneficiaryId
      ? [Promise.resolve({ results: [] as Beneficiary[] }), Promise.resolve({ results: [] as BeneficiaryHousehold[] })] as const
      : [
          api.get<{ results: Beneficiary[] }>(`${base.value}/beneficiaries?limit=200`),
          api.get<{ results: BeneficiaryHousehold[] }>(`${base.value}/households?limit=200`),
        ] as const;
    const [d, b, h] = await Promise.all([
      api.get<{ count: number; results: Distribution[] }>(`${base.value}/distributions?${dp}`),
      ...lists,
    ]);
    distributions.value = d.results;
    // Signature links are per viewer and end after 15–30 minutes: note when each arrived (memory only, never stored).
    for (const row of d.results) if (row.signature_url) noteLinkSeen(row.signature_url);
    beneficiaries.value = b.results;
    households.value = h.results;
    loadFailed.value = false;
  } catch (e) {
    loadFailed.value = true;
    toast.error(api.resolveError(e));
  } finally {
    loading.value = false;
    refreshing.value = false;
  }
}
watch([() => props.beneficiaryId, aidFilter], refresh, { immediate: true });

function recipientName(d: Distribution) {
  return d.beneficiary_name || d.household_code || "—";
}

// ── Add flow ──
const showAdd = ref(false);

function onSaved() {
  showAdd.value = false;
  void refresh();
}

// ── Row-level signature capture / replace ──
const signatureTarget = ref<Distribution | null>(null);
const signatureSaving = ref(false);
const rowSignatureError = ref("");
const rowSigPad = ref<{ getSignature: () => Promise<Blob | null>; clear: () => void } | null>(null);

function openSignature(d: Distribution) {
  rowSignatureError.value = "";
  signatureTarget.value = d;
}

async function saveRowSignature() {
  if (!signatureTarget.value || signatureSaving.value) return;
  const blob = await rowSigPad.value?.getSignature();
  if (!blob) {
    rowSignatureError.value = t("beneficiaries.signatureRequired");
    return;
  }
  signatureSaving.value = true;
  try {
    const fd = new FormData();
    fd.append("file", blob, blob instanceof File ? blob.name : "signature.png");
    await api.postFile<Distribution>(`${base.value}/distributions/${signatureTarget.value.id}/signature`, fd);
    toast.success(t("beneficiaries.signatureSaved"));
    signatureTarget.value = null;
    await refresh();
  } catch (e) {
    toast.error(api.resolveError(e));
  } finally {
    signatureSaving.value = false;
  }
}

async function remove(d: Distribution) {
  if (!(await dialog.confirm({ message: t("beneficiaries.deleteDistributionConfirm"), danger: true, confirmText: t("common.delete") }))) return;
  try {
    await api.delete(`${base.value}/distributions/${d.id}`);
    await refresh();
    } catch (e) {
    toast.error(api.resolveError(e));
  }
}

// ── Signed acknowledgment sheet (printable) ──
/** A fresh signature link for one distribution: the list is read again (the old link may have expired). */
async function freshSignatureLink(id: string): Promise<string | null> {
  await refresh();
  return distributions.value.find((row) => row.id === id)?.signature_url || null;
}
async function printSheet(d: Distribution) {
  const w = window.open("", "_blank");
  if (!w) { toast.error(t("beneficiaries.popupBlocked")); return; }
  if (d.signature_url && !isLinkFresh(d.signature_url)) {
    await refresh();
    d = distributions.value.find((row) => row.id === d.id) ?? d;
  }
  const org = charity.current.value?.name || "";
  printDistributionSheet(w, distributionSheetDocument(d, { t, fmt, org, recipient: recipientName(d) }));
}
</script>

<template>
  <div>
    <div class="mb-3 flex flex-wrap items-center justify-between gap-2">
      <label class="w-full sm:w-56">
        <span class="sr-only">{{ t("beneficiaries.aidType") }}</span>
        <UiSelect v-model="aidFilter" :options="aidOptions" :placeholder="t('beneficiaries.allAidTypes')" size="sm" />
      </label>
      <UiButton v-if="canEdit" size="sm" @click="showAdd = true"><Plus class="size-3.5" /> {{ t("beneficiaries.addDistribution") }}</UiButton>
    </div>

    <UiSkeletonList v-if="loading" variant="table" :rows="4" />

    <UiErrorState v-else-if="loadFailed && !distributions.length" compact @retry="refresh" />

    <EmptyState
      v-else-if="!distributions.length && aidFilter"
      variant="filtered"
      :title="t('common.noMatches')"
      :description="t('common.noMatchesHint')"
      @clear="aidFilter = ''"
    />

    <EmptyState v-else-if="!distributions.length" :title="t('beneficiaries.noDistributions')" :icon="Package" />

    <UiCard v-else :class="`overflow-x-auto transition-opacity duration-150 ${refreshing ? 'opacity-60' : ''}`">
      <table class="w-full text-sm" :aria-busy="refreshing">
        <thead class="bg-slate-50 text-xs uppercase tracking-wider text-slate-600">
          <tr>
            <th scope="col" class="py-2 text-left" :class="pad">{{ t("beneficiaries.aidType") }}</th>
            <th v-if="showRecipient" scope="col" class="py-2 text-left" :class="pad">{{ t("beneficiaries.recipient") }}</th>
            <th scope="col" class="py-2 text-right" :class="pad">{{ t("beneficiaries.quantity") }}</th>
            <th scope="col" class="py-2 text-left" :class="pad">{{ t("beneficiaries.date") }}</th>
            <th v-if="!compact" scope="col" class="py-2 text-center" :class="pad">{{ t("beneficiaries.signature") }}</th>
            <th scope="col" class="py-2 text-left" :class="pad">{{ t("beneficiaries.status") }}</th>
            <th scope="col" :class="compact ? 'w-10' : 'w-28'"><span class="sr-only">{{ t("common.actions") }}</span></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="d in distributions" :key="d.id" class="border-t border-slate-100 hover:bg-slate-50/50">
            <td class="py-2 font-medium" :class="pad">{{ t(`beneficiaries.aid_${d.aid_type}`) }}</td>
            <td v-if="showRecipient" class="py-2" :class="pad">{{ recipientName(d) }}</td>
            <td class="py-2 text-right tabular-nums" :class="pad">{{ fmt.number(d.quantity) }} {{ d.unit }}</td>
            <td class="whitespace-nowrap py-2" :class="pad">{{ fmt.date(d.distributed_at) }}</td>
            <td v-if="!compact" class="py-2 text-center" :class="pad">
              <PrivateFileLink v-if="d.signature_url" :href="d.signature_url" :refresh="() => freshSignatureLink(d.id)" class="inline-flex" data-testid="signature-link">
                <img :src="d.signature_url" :alt="t('beneficiaries.signatureOf', { name: recipientName(d) })" class="inline-block h-7 rounded border bg-logo-surface" />
              </PrivateFileLink>
              <span v-else class="inline-flex items-center gap-1 text-xs text-amber-800">{{ t("beneficiaries.unsigned") }}</span>
            </td>
            <td class="py-2 text-xs" :class="pad">
              {{ t(`beneficiaries.dst_${d.status}`) }}
              <span v-if="compact && !d.signature_url" class="block text-v2-waiting">{{ t("beneficiaries.unsigned") }}</span>
            </td>
            <td v-if="compact" class="px-1 py-1 text-right">
              <BeneficiaryDistributionRowMenu
                :label="t(`beneficiaries.aid_${d.aid_type}`)"
                :can-sign="canSign"
                :can-edit="canEdit"
                @sign="openSignature(d)"
                @print="printSheet(d)"
                @remove="remove(d)"
              />
            </td>
            <td v-else class="whitespace-nowrap px-2 py-1 text-right">
              <UiIconButton v-if="canSign" size="sm" :label="t('beneficiaries.captureSignature')" @click="openSignature(d)">
                <PenLine class="size-4" />
              </UiIconButton>
              <UiIconButton size="sm" :label="t('beneficiaries.printSheet')" @click="printSheet(d)">
                <Printer class="size-4" />
              </UiIconButton>
              <UiIconButton v-if="canEdit" size="sm" variant="danger" :label="t('beneficiaries.deleteDistribution')" @click="remove(d)">
                <Trash2 class="size-4" />
              </UiIconButton>
            </td>
          </tr>
        </tbody>
      </table>
    </UiCard>

    <BeneficiaryDistributionModal
      :open="showAdd"
      :charity-id="charityId"
      :beneficiary-id="beneficiaryId"
      :beneficiaries="beneficiaries"
      :households="households"
      :aid-types="AID_TYPES"
      @close="showAdd = false"
      @saved="onSaved"
    />

    <!-- Row signature capture / replace -->
    <UiModal :open="!!signatureTarget" :title="t('beneficiaries.captureSignature')" @close="signatureTarget = null">
      <form v-if="signatureTarget" class="space-y-3" @submit.prevent="saveRowSignature">
        <p class="text-sm text-muted-foreground">
          {{ t(`beneficiaries.aid_${signatureTarget.aid_type}`) }} · {{ recipientName(signatureTarget) }}
        </p>
        <BeneficiarySignaturePad ref="rowSigPad" :error="rowSignatureError" @change="rowSignatureError = ''" />
        <div class="mt-5 flex justify-end gap-2 border-t pt-4">
          <UiButton variant="outline" type="button" @click="signatureTarget = null">{{ t("common.cancel") }}</UiButton>
          <UiButton type="submit" :loading="signatureSaving" data-testid="save-row-signature">
            <Check v-if="!signatureSaving" class="size-3.5" /> {{ signatureSaving ? t("common.saving") : t("common.save") }}
          </UiButton>
        </div>
      </form>
    </UiModal>
  </div>
</template>
