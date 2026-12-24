<script setup lang="ts">
import { computed, toRef } from "vue";
import { FileUp, Plus } from "lucide-vue-next";
import PageHeader from "~/components/PageHeader.vue";
import PeopleExportGroup from "~/components/people/PeopleExportGroup.vue";
import UiActionBar from "~/components/ui/ActionBar.vue";
import UiButton from "~/components/ui/Button.vue";
import UiDataList from "~/components/ui/DataList.vue";
import UiFilterBar from "~/components/ui/FilterBar.vue";
import UiFilterBarControls from "~/components/ui/FilterBarControls.vue";
import UiStatusBadge from "~/components/ui/StatusBadge.vue";
import { usePeopleList } from "~/composables/usePeopleList";
import { useRecordPanel } from "~/composables/useRecordPanel";
import { useQueryFilters } from "~/composables/useQueryFilters";
import type { DataListColumn } from "~/utils/dataList";
import { activeFilterCount, withValue, type FilterDef, type FilterValue } from "~/utils/filterBar";
import { familyOfPerson, PEOPLE_KINDS, type PeopleExtraFilter, type PeopleKindKey, type PersonCell, type PersonRow } from "~/utils/peopleKinds";

/**
 * The people list: one page for every people kind. Search and status family chips (in the URL), import and export in
 * the same place, one primary action. The kind's definition (`utils/peopleKinds.ts`) says where the rows come from and
 * who may do what; the page supplies the add / import dialogs through `add` / `import`, puts kind-only actions in
 * `#more` (behind "⋯" on phones) and its own filters in `extraFilters` (read once, so pass every key from the start; a
 * `segment` one is drawn on its own beside the bar). `recordPanel` (fixed per page): a row opens the `#panel` slot's
 * record panel (`?item=`). `hideHeader`: a page with tabs draws its own one header above them.
 */
const props = withDefaults(defineProps<{ kind: PeopleKindKey; charityId?: string; extraFilters?: PeopleExtraFilter[]; recordPanel?: boolean; hideHeader?: boolean }>(), { charityId: undefined, extraFilters: () => [], recordPanel: false, hideHeader: false });
const emit = defineEmits<{ add: []; import: [] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const charity = useCharity();
const def = computed(() => PEOPLE_KINDS[props.kind]);
const label = (key: string) => t(`${def.value.labels}.${key}`);

const can = (codename?: string) => !!codename && charity.hasPermission(codename);
const canCreate = computed(() => can(def.value.permissions.create));
const canImport = computed(() => (def.value.permissions.import ?? []).some(can));
const exportFiles = computed(() => (can(def.value.permissions.export) ? (def.value.exports ?? []) : []));

const filters = useQueryFilters(["q", "status", ...props.extraFilters.map((f) => f.key)]);
const list = usePeopleList(def, filters, toRef(props, "charityId"), toRef(props, "extraFilters"));
const panel = props.recordPanel ? useRecordPanel({ ids: () => list.rows.value.map((row) => row.id) }) : null;
const visibleStatuses = computed(() => def.value.statuses.filter((status) => {
  const needs = def.value.statusPermissions?.[status];
  return !needs || can(needs);
}));
const filterDefs = computed<FilterDef[]>(() => [
  {
    type: "chips",
    key: "status",
    label: t("people.filters.status"),
    options: visibleStatuses.value.map((value) => ({ value, label: t(def.value.statusLabelKey(value)), family: familyOfPerson(def.value, value) })),
  },
  ...props.extraFilters.filter((f) => !f.segment).map(toFilterDef),
]);
/** View switches (active / archive) stand apart from the filter chips, so the two never read as one row of choices. */
const segmentDefs = computed<FilterDef[]>(() => props.extraFilters.filter((f) => f.segment).map(toFilterDef));
function toFilterDef(f: PeopleExtraFilter): FilterDef {
  return f.type === "select"
    ? { type: "select", key: f.key, label: f.label, placeholder: f.placeholder, options: f.options }
    : { type: "chips", key: f.key, label: f.label, options: f.options, defaultValue: f.options.find((o) => f.fallback && (o.apiValue ?? o.value) === f.fallback)?.value };
}
function setSegment(key: string, value: FilterValue | undefined) {
  filters.value = withValue(filters.value, key, value);
}
const fmt = useFormat();
function display(value: PersonCell, format?: "date"): string | number | null {
  return format === "date" && typeof value === "string" ? fmt.date(value) : value;
}
const filtered = computed(() => activeFilterCount([...filterDefs.value, ...segmentDefs.value], filters.value) > 0 || !!filters.value.q);
// With no record at all the filters have nothing to narrow, so the empty state with its add button comes first.
// A kind with its own filters (active / archive) keeps them: an empty default view may hide archived rows.
const noRecords = computed(() => !props.extraFilters.length && !filtered.value && !list.loading.value && !list.error.value && !list.rows.value.length);
const isBlank = (cell: PersonCell | undefined) => cell === null || cell === undefined || cell === "";
// A `hideWhenEmpty` column (a beneficiary's age) is dropped while every loaded row leaves it blank: no column of "—".
const shownColumns = computed(() => def.value.columns.filter((column) => !column.hideWhenEmpty || list.rows.value.some((row) => !isBlank(row.cells[column.key]))));
const columns = computed<DataListColumn<PersonRow>[]>(() => shownColumns.value.map((column) => ({
  key: column.key,
  label: t(column.labelKey),
  role: column.role,
  numeric: column.numeric,
  hideOnCard: column.hideOnCard,
  value: (row: PersonRow) => display(row.cells[column.key] ?? null, column.format),
})));

async function exportAs(format: string) {
  const path = exportFiles.value.find((file) => file.format === format)?.path;
  if (!path || !props.charityId) return;
  const { status, q } = filters.value;
  const first = (value: FilterValue | undefined) => (Array.isArray(value) ? value[0] : value) || undefined;
  try {
    const { truncatedAt } = await api.downloadExport(path(props.charityId, { status: first(status), q: first(q)?.trim() || undefined }));
    // The server cut the file at its row limit: say so, the file alone would look complete.
    if (truncatedAt) toast.warning(t("common.exportTruncated", { count: truncatedAt }), { duration: 0 });
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}
</script>

<template>
  <div data-testid="people-list" :data-kind="kind">
    <PageHeader v-if="!hideHeader" :title="label('title')" :description="label('subtitle')" :icon="def.icon">
      <template #actions>
        <UiActionBar primary="add" :wide-keep="1">
          <slot name="more" />
          <UiButton v-if="canImport" key="import" variant="outline" data-testid="people-import" @click="emit('import')">
            <FileUp class="size-4" aria-hidden="true" /> {{ t("people.import") }}
          </UiButton>
          <PeopleExportGroup key="export" :formats="exportFiles.map((file) => file.format)" @pick="exportAs" />
          <UiButton v-if="canCreate" key="add" data-testid="people-add" @click="emit('add')">
            <Plus class="size-4" aria-hidden="true" /> {{ label("add") }}
          </UiButton>
        </UiActionBar>
      </template>
    </PageHeader>

    <slot name="above" />

    <div v-if="!noRecords" class="mb-v2-16 flex flex-wrap items-center gap-v2-8">
      <UiFilterBar v-model="filters" class="min-w-0 flex-1" :filters="filterDefs" :search-placeholder="label('search')" />
      <UiFilterBarControls v-if="segmentDefs.length" :filters="segmentDefs" :model="filters" class="shrink-0" data-testid="people-segments" @set="setSegment" />
    </div>

    <UiDataList
      :rows="list.rows.value"
      :columns="columns"
      row-key="id"
      :label="label('title')"
      :row-to="(row: PersonRow) => def.detailPath(row.id)"
      :panel="panel ?? undefined"
      :loading="list.loading.value"
      :error="list.error.value"
      :retrying="list.loading.value"
      :filtered="filtered"
      :empty-title="label('empty')"
      :empty-description="label('emptyHint')"
      :total="def.paged ? list.total.value : undefined"
      @retry="list.reload"
      @clear-filters="filters = {}"
    >
      <template #cell-status="{ row }">
        <UiStatusBadge :family="familyOfPerson(def, row.status)" :label="t(def.statusLabelKey(row.status))" />
      </template>
      <template #empty-actions>
        <UiButton v-if="canCreate" size="sm" @click="emit('add')"><Plus class="size-4" aria-hidden="true" /> {{ label("add") }}</UiButton>
        <UiButton v-if="canImport" size="sm" variant="outline" @click="emit('import')"><FileUp class="size-4" aria-hidden="true" /> {{ t("people.import") }}</UiButton>
      </template>
      <template v-if="list.hasMore.value" #footer>
        <div class="flex justify-center">
          <UiButton variant="outline" :loading="list.loadingMore.value" :disabled="list.refreshing.value" data-testid="people-more" @click="list.loadMore">{{ t("common.loadMore") }}</UiButton>
        </div>
      </template>
    </UiDataList>
    <slot v-if="panel" name="panel" :panel="panel" :reload="list.reload" />
  </div>
</template>
