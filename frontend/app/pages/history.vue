<script setup lang="ts">
import type { SelectOption } from "~/components/ui/Select.vue";
import type { Membership } from "~/types";
import type { HistoryFilterValues } from "~/types/history";
import { EMPTY_FILTERS, filtersToQuery, hasActiveFilters, readFilters, writeFilters } from "~/utils/history";
import HistoryCamLayout from "~/components/history/HistoryCamLayout.vue";
import { useReturnLink } from "~/composables/useReturnLink";

definePageMeta({ middleware: "auth" });

const { t } = useI18n();
const api = useApi();
const charity = useCharity();
const route = useRoute();
const router = useRouter();
usePageTitle(computed(() => t("history.title")));
// Opened from the settings, so the back link goes there (to the section it came from when there is one).
const back = useReturnLink(() => ({ to: "/settings", label: t("nav.settings") }), "/settings");

const charityId = computed(() => charity.current.value?.id);
// Without history.view_all people see their own changes (a record's history opens from its page).
const seesAll = computed(() => charity.hasPermission("history.view_all"));

// Filters live in the URL; one replace per change (two quick replaces would undo each other).
const filters = computed(() => readFilters(route.query));
function setFilters(next: HistoryFilterValues) {
  void router.replace({ query: writeFilters(route.query, next) });
}
function clearFilters() {
  setFilters({ ...EMPTY_FILTERS, mine: filters.value.mine });
}

const query = computed(() => filtersToQuery(filters.value, seesAll.value));
const filtered = computed(() => hasActiveFilters(filters.value, seesAll.value));
const history = useChangeHistory(() => query.value);

// The first load shows a skeleton; a new filter keeps the current list on screen.
watch([charityId, () => JSON.stringify(query.value)], ([id], [oldId]) => {
  if (id) void history.load(id === oldId);
}, { immediate: true });

const people = ref<SelectOption[]>([]);
// Tenant: a switch empties the person filter at once and a late member list of the charity before is dropped.
watch(charityId, () => (people.value = []), { flush: "sync" });
watch([charityId, seesAll], async ([id, all]) => {
  if (!id || !all) return;
  const members = await api.get<Membership[]>(`/charities/${id}/members`).catch(() => [] as Membership[]);
  if (id !== charityId.value) return;
  people.value = members
    .map((member) => ({ value: member.user_id, label: member.user_name || member.user_email }));
}, { immediate: true });

const emptyTitle = computed(() => (query.value.mine ? t("history.empty.mineTitle") : t("history.empty.title")));
const emptyHint = computed(() => (query.value.mine ? t("history.empty.mineHint") : t("history.empty.hint")));
</script>

<template>
  <HistoryCamLayout
    :history="history"
    :filters="filters"
    :sees-all="seesAll"
    :people="people"
    :filtered="filtered"
    :empty-title="emptyTitle"
    :empty-hint="emptyHint"
    :back="back"
    @update:filters="setFilters"
    @clear="clearFilters"
  />
</template>
