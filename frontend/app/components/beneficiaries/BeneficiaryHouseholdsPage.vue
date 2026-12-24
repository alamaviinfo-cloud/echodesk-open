<script setup lang="ts">
import { computed, toRef, watch } from "vue";
import { Plus } from "lucide-vue-next";
import type { BeneficiaryHousehold } from "~/types";
import UiButton from "~/components/ui/Button.vue";
import UiDataList from "~/components/ui/DataList.vue";
import UiFilterBar from "~/components/ui/FilterBar.vue";
import UiStatusBadge from "~/components/ui/StatusBadge.vue";
import { HOUSEHOLD_STATUSES, useBeneficiaryHouseholds } from "~/composables/useBeneficiaryHouseholds";
import { useQueryFilters } from "~/composables/useQueryFilters";
import type { DataListColumn } from "~/utils/dataList";
import { activeFilterCount, type FilterDef } from "~/utils/filterBar";
import { BENEFICIARY_FAMILY } from "~/utils/statusFamilies";
import { familyOf } from "~/utils/status";

/**
 * The Households tab of `/beneficiaries` in the people template: search + status + Active/Archive in the URL
 * (the keys `q`, `status`, `scope`) and the households as a `UiDataList`. The page draws the one header above
 * its tabs ("Add household" is its primary on this tab). A row opens the household's record page, where
 * an editor changes it in place.
 */
const props = defineProps<{ charityId?: string }>();
const emit = defineEmits<{ "add-household": [] }>();

const { t } = useI18n();
const charity = useCharity();
const canCreate = computed(() => charity.hasPermission("beneficiaries.create"));

const filters = useQueryFilters(["q", "status", "scope"]);
const list = useBeneficiaryHouseholds(toRef(props, "charityId"), filters);
const filterDefs = computed<FilterDef[]>(() => [
  {
    type: "chips", key: "status", label: t("people.filters.status"),
    options: HOUSEHOLD_STATUSES.map((value) => ({ value, label: t(`beneficiaries.st_${value}`), family: familyOf(BENEFICIARY_FAMILY, value) })),
  },
  { type: "chips", key: "scope", label: t("beneficiaries.scopeLabel"), options: [{ value: "archived", label: t("beneficiaries.archived") }] },
]);
const filtered = computed(() => activeFilterCount(filterDefs.value, filters.value) > 0 || !!filters.value.q);

const location = (h: BeneficiaryHousehold) => [h.community, h.district, h.city].filter(Boolean).join(", ") || null;
const columns = computed<DataListColumn<BeneficiaryHousehold>[]>(() => [
  { key: "head_name", label: t("people.facts.householdHead"), role: "primary" },
  { key: "code", label: t("beneficiaries.code"), role: "secondary", class: "font-mono" },
  { key: "location", label: t("people.facts.location"), hideBelow: "lg", value: location },
  { key: "member_count", label: t("beneficiaries.members"), numeric: true, align: "end" },
  { key: "family_size", label: t("beneficiaries.familySize"), numeric: true, align: "end", hideBelow: "lg" },
  { key: "status", label: t("beneficiaries.status") },
]);

const openHousehold = (row: BeneficiaryHousehold) => navigateTo(`/beneficiaries/households/${row.id}`);

defineExpose({ reload: list.reload });
</script>

<template>
  <div data-testid="households-page">
    <UiFilterBar v-model="filters" class="mb-v2-16" :filters="filterDefs" :search-placeholder="t('beneficiaries.searchPlaceholder')" />
    <UiDataList
      :rows="list.rows.value"
      :columns="columns"
      row-key="id"
      :label="t('beneficiaries.tabHouseholds')"
      clickable
      :loading="list.loading.value"
      :error="list.error.value"
      :retrying="list.loading.value"
      :filtered="filtered"
      :empty-title="t('beneficiaries.emptyHouseholds')"
      :empty-description="t('beneficiaries.emptyHouseholdsHint')"
      :total="list.total.value"
      @row-click="openHousehold"
      @retry="list.reload"
      @clear-filters="filters = {}"
    >
      <template #cell-head_name="{ row }">
        {{ row.head_name || "—" }}
        <span v-if="row.is_refugee" class="text-v2-caption text-v2-muted"> · {{ t("beneficiaries.refugee") }}</span>
        <span v-if="row.female_headed" class="ms-v2-4 text-v2-caption text-v2-muted"> · {{ t("beneficiaries.femaleHeadedBadge") }}</span>
      </template>
      <template #cell-status="{ row }">
        <UiStatusBadge :family="familyOf(BENEFICIARY_FAMILY, row.status)" :label="t(`beneficiaries.st_${row.status}`)" />
      </template>
      <template #empty-actions>
        <UiButton v-if="canCreate" size="sm" @click="emit('add-household')"><Plus class="size-4" aria-hidden="true" /> {{ t("beneficiaries.addHousehold") }}</UiButton>
      </template>
      <template v-if="list.hasMore.value" #footer>
        <div class="flex justify-center">
          <UiButton variant="outline" :loading="list.loadingMore.value" data-testid="households-more" @click="list.loadMore">{{ t("common.loadMore") }}</UiButton>
        </div>
      </template>
    </UiDataList>
  </div>
</template>
