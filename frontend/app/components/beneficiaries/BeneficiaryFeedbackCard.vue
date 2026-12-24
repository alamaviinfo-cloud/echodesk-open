<script setup lang="ts">
import { Plus, ShieldAlert, Trash2 } from "lucide-vue-next";
import type { BeneficiaryFeedbackItem } from "~/types";
import { toRef } from "vue";
import type { DataListColumn } from "~/utils/dataList";
import UiDataList from "~/components/ui/DataList.vue";
import UiSection from "~/components/ui/Section.vue";
import UiStatusBadge from "~/components/ui/StatusBadge.vue";
import BeneficiaryFeedbackAddModal from "~/components/beneficiaries/BeneficiaryFeedbackAddModal.vue";
import BeneficiaryFeedbackDetailModal from "~/components/beneficiaries/BeneficiaryFeedbackDetailModal.vue";
import { FEEDBACK_FAMILY } from "~/utils/statusFamilies";
import { familyOf } from "~/utils/status";
import {
  FEEDBACK_STATUSES, FEEDBACK_TYPES, feedbackContentHidden, feedbackRecipientHidden, useBeneficiaryFeedback,
} from "~/composables/useBeneficiaryFeedback";

/**
 * The person's page "Feedback" tab of one beneficiary: the list, type/status filters, add, detail
 * (status, assignee, resolution) and delete in the people template. Hidden content says "hidden", never "anonymous".
 */
const props = defineProps<{ charityId: string; beneficiaryId: string; canEdit: boolean }>();

const { t } = useI18n();
const fmt = useFormat();
const dialog = useConfirm();
const { rows, loading, error, typeFilter, statusFilter, filtered, refresh, remove, clearFilters } = useBeneficiaryFeedback(
  toRef(props, "charityId"),
  toRef(props, "beneficiaryId"),
);

const typeOptions = computed(() => FEEDBACK_TYPES.map((ty) => ({ value: ty, label: t(`beneficiaries.fb_${ty}`) })));
const statusOptions = computed(() => FEEDBACK_STATUSES.map((s) => ({ value: s, label: t(`beneficiaries.fs_${s}`) })));
const showAdd = ref(false);
const detail = ref<BeneficiaryFeedbackItem | null>(null);

function recipientName(f: BeneficiaryFeedbackItem) {
  if (feedbackRecipientHidden(f)) return t("common.hidden");
  return f.beneficiary_name || f.contact_name || f.household_code || t("beneficiaries.anonymous");
}

const columns = computed<DataListColumn<BeneficiaryFeedbackItem>[]>(() => [
  { key: "message", label: t("beneficiaries.message"), role: "primary", class: "max-w-xs" },
  { key: "type", label: t("beneficiaries.fbType") },
  { key: "date", label: t("beneficiaries.date"), role: "secondary", value: (f) => fmt.date(f.created_at) },
  // Who gave the feedback (not a "recipient"); satisfaction on its 1–5 scale.
  { key: "recipient", label: t("beneficiaries.fbFrom"), hideBelow: "xl" },
  { key: "satisfaction", label: t("beneficiaries.satisfaction"), numeric: true, align: "end", value: (f) => (f.satisfaction === null ? null : t("beneficiaries.satisfactionOf", { n: fmt.number(f.satisfaction) })) },
  { key: "status", label: t("beneficiaries.fbStatus") },
]);

function onAdded() {
  showAdd.value = false;
  void refresh();
}
function onSaved() {
  detail.value = null;
  void refresh();
}
async function confirmRemove(f: BeneficiaryFeedbackItem) {
  if (!(await dialog.confirm({ message: t("beneficiaries.deleteFeedbackConfirm"), danger: true, confirmText: t("common.delete") }))) return;
  await remove(f.id);
}
</script>

<template>
  <UiSection :title="t('beneficiaries.feedback')" flush data-testid="beneficiary-feedback-v2">
    <template v-if="canEdit" #action>
      <UiButton variant="outline" size="sm" data-testid="feedback-add" @click="showAdd = true">
        <Plus class="size-4" /> {{ t("beneficiaries.addFeedback") }}
      </UiButton>
    </template>
    <div class="space-y-v2-12">
      <div class="flex flex-wrap gap-v2-8">
        <label class="w-full sm:w-44">
          <span class="sr-only">{{ t("beneficiaries.fbType") }}</span>
          <UiSelect v-model="typeFilter" :options="typeOptions" :placeholder="t('beneficiaries.allTypes')" size="sm" />
        </label>
        <label class="w-full sm:w-44">
          <span class="sr-only">{{ t("beneficiaries.fbStatus") }}</span>
          <UiSelect v-model="statusFilter" :options="statusOptions" :placeholder="t('beneficiaries.allFbStatuses')" size="sm" />
        </label>
      </div>
      <UiDataList
        :rows="rows"
        :columns="columns"
        row-key="id"
        :label="t('beneficiaries.feedback')"
        :loading="loading"
        :error="error"
        :filtered="filtered"
        :empty-title="t('beneficiaries.noFeedback')"
        clickable
        @row-click="detail = $event"
        @retry="refresh"
        @clear-filters="clearFilters"
      >
        <template #cell-message="{ row }">
          <span class="block truncate" data-testid="feedback-open">
            <UiHiddenValue v-if="feedbackContentHidden(row)" />
            <template v-else>{{ row.message || t("beneficiaries.noMessage") }}</template>
            <span class="sr-only">{{ t("beneficiaries.openFeedback", { name: recipientName(row) }) }}</span>
          </span>
        </template>
        <template #cell-type="{ row }">
          <span class="inline-flex flex-wrap items-center gap-v2-4">
            <span class="rounded-full border border-v2-border bg-v2-subtle px-v2-8 py-0.5 text-v2-caption text-v2-text">{{ t(`beneficiaries.fb_${row.type}`) }}</span>
            <span v-if="row.is_sensitive" class="inline-flex items-center gap-v2-4 text-v2-caption text-v2-problem">
              <ShieldAlert class="size-3.5" aria-hidden="true" /> {{ t("beneficiaries.sensitiveBadge") }}
            </span>
          </span>
        </template>
        <template #cell-recipient="{ row }">
          <UiHiddenValue v-if="feedbackRecipientHidden(row)" />
          <template v-else>{{ recipientName(row) }}</template>
        </template>
        <template #cell-status="{ row }">
          <UiStatusBadge :family="familyOf(FEEDBACK_FAMILY, row.status)" :label="t(`beneficiaries.fs_${row.status}`)" />
        </template>
        <template v-if="canEdit" #actions="{ row }">
          <UiIconButton v-if="!feedbackContentHidden(row)" size="sm" variant="danger" :label="t('beneficiaries.deleteFeedback')" data-testid="feedback-delete" @click="confirmRemove(row)"><Trash2 class="size-4" /></UiIconButton>
        </template>
      </UiDataList>
    </div>
    <BeneficiaryFeedbackAddModal :open="showAdd" :charity-id="charityId" :beneficiary-id="beneficiaryId" @close="showAdd = false" @saved="onAdded" />
    <BeneficiaryFeedbackDetailModal :charity-id="charityId" :item="detail" :recipient="detail ? recipientName(detail) : ''" :can-edit="canEdit && !(detail && feedbackContentHidden(detail))" @close="detail = null" @saved="onSaved" />
  </UiSection>
</template>
