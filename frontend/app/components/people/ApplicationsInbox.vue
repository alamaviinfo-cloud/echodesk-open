<script setup lang="ts">
import { computed, ref, toRef } from "vue";
import { Check, Download, Plus } from "lucide-vue-next";
import UiButton from "~/components/ui/Button.vue";
import UiDataList from "~/components/ui/DataList.vue";
import UiFilterBar from "~/components/ui/FilterBar.vue";
import UiStatusBadge from "~/components/ui/StatusBadge.vue";
import ApplicationRowBadges from "~/components/applications/ApplicationRowBadges.vue";
import ApplicationPanel from "~/components/applications/cam/ApplicationPanel.vue";
import { useRecordPanel } from "~/composables/useRecordPanel";
import { useApplicationInboxFilters } from "~/composables/useApplicationInboxFilters";
import { useApplicationsInbox, type InboxRow } from "~/composables/useApplicationsInbox";
import { useQueryFilters } from "~/composables/useQueryFilters";
import type { ApplicationKind, ApplicationStatus } from "~/types/applications";
import type { DataListColumn } from "~/utils/dataList";
import { INBOX_FILTER_KEYS } from "~/utils/applicationFilters";
import { activeFilterCount, isEmptyValue, type FilterDef } from "~/utils/filterBar";
import { APPLICATION_FAMILY } from "~/utils/statusFamilies";

/**
 * The applications list: kind and status filters in the URL, each row opens the application; an open one can be
 * accepted from its row. With no form yet the empty state leads to making the first one. Volunteer applications can
 * also be filtered by form, answers and documents asked for, and exported as CSV.
 */
const props = defineProps<{ charityId?: string; kinds: ApplicationKind[]; editableKinds: ApplicationKind[]; hasForms: boolean | null }>();
const emit = defineEmits<{ "create-form": [] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();
const dialog = useConfirm();
const fmt = useFormat();
const filters = useQueryFilters(["q", "kind", "status", ...INBOX_FILTER_KEYS]);
const inbox = useApplicationsInbox(toRef(props, "charityId"), filters, toRef(props, "kinds"), toRef(props, "editableKinds"));
const extra = useApplicationInboxFilters(toRef(props, "charityId"), inbox.volunteer, filters);
const accepting = ref<string | null>(null);
// An application opens beside the list (`?item=app-<id>`, up and down through those on screen) and is decided there.
const panel = useRecordPanel({ ids: () => inbox.rows.value.map((row) => row.key) });

const STATUSES = ["new", "duplicate", "accepted", "rejected"] as const;
const kindLabel = (kind: ApplicationKind) => t(`people.applications.kinds.${kind}`);
// A duplicate means "look before accepting", which is a waiting state here and not an error.
const familyOf = (status: ApplicationStatus) => (status === "duplicate" ? "waiting" : APPLICATION_FAMILY[status]);
const statusWord = (status: string) => (status === "duplicate" ? t("people.applications.duplicate") : t(`applications.statuses.${status}`));
const filterDefs = computed<FilterDef[]>(() => [
  ...(props.kinds.length > 1
    ? [{ type: "select" as const, key: "kind", label: t("people.applications.kind"), placeholder: t("people.applications.allKinds"), options: props.kinds.map((value) => ({ value, label: kindLabel(value) })) }]
    : []),
  { type: "chips", key: "status", label: t("people.filters.status"), options: STATUSES.map((value) => ({ value, label: statusWord(value), family: familyOf(value) })) },
  ...extra.defs.value,
]);
// Any key in the URL narrows the list, also one whose filter is not offered right now (a `?form=` link while the form
// filters wait for the volunteer kind), so such a list is never mistaken for an empty inbox.
const filtered = computed(() => activeFilterCount(filterDefs.value, filters.value) > 0 || Object.values(filters.value).some((value) => !isEmptyValue(value)));
// With no application at all the filters have nothing to narrow: the empty state comes first (as on the child files list).
const noRows = computed(() => !inbox.loading.value && !inbox.error.value && !filtered.value && inbox.total.value === 0);
const noForms = computed(() => props.hasForms === false && props.editableKinds.length > 0);
const columns = computed<DataListColumn<InboxRow>[]>(() => [
  { key: "name", label: t("people.columns.name"), role: "primary" },
  { key: "kind", label: t("people.applications.kind"), role: "secondary", value: (row) => kindLabel(row.kind) },
  { key: "status", label: t("people.columns.status") },
  { key: "createdAt", label: t("people.applications.received"), value: (row) => fmt.date(row.createdAt) },
]);

async function accept(row: InboxRow) {
  const ok = await dialog.confirm({
    title: t("people.applications.acceptTitle", { name: row.name }),
    message: t(`applications.review.acceptMessage.${row.kind}`),
    confirmText: t("people.applications.accept"),
    subject: row.name,
  });
  if (!ok) return;
  accepting.value = row.key;
  try {
    await inbox.accept(row);
    toast.success(t("applications.review.done.accept"));
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    accepting.value = null;
  }
}
</script>

<template>
  <div data-testid="applications-inbox">
    <UiFilterBar v-if="!noRows" v-model="filters" class="mb-v2-16" :filters="filterDefs" :search-placeholder="t('people.applications.search')" />
    <div v-if="extra.canExport.value && !noRows" class="mb-v2-8 flex justify-end">
      <UiButton size="sm" variant="outline" :loading="extra.exporting.value" data-testid="applications-export" @click="extra.exportCsv(inbox.baseParams())">
        <Download class="size-4" aria-hidden="true" /> {{ t("applications.inbox.export") }}
      </UiButton>
    </div>
    <UiDataList
      :rows="inbox.rows.value"
      :columns="columns"
      row-key="key"
      :label="t('people.applications.title')"
      :row-to="(row: InboxRow) => row.to"
      :panel="panel"
      :loading="inbox.loading.value"
      :error="inbox.error.value"
      :filtered="filtered"
      :empty-title="noForms ? t('people.applications.noForms') : t('people.applications.empty')"
      :empty-description="noForms ? t('people.applications.noFormsHint') : t('people.applications.emptyHint')"
      :total="inbox.total.value"
      @retry="inbox.reload"
      @clear-filters="filters = {}"
    >
      <template #cell-status="{ row }">
        <span class="inline-flex flex-wrap items-center gap-1">
          <UiStatusBadge :family="familyOf(row.status)" :label="statusWord(row.status)" />
          <ApplicationRowBadges :language="row.language" :documents-requested="row.documentsRequested" />
        </span>
      </template>
      <template #actions="{ row }">
        <UiButton v-if="row.acceptable" size="sm" variant="outline" class="relative z-10" :loading="accepting === row.key" :data-testid="`accept-${row.id}`" @click="accept(row)">
          <Check class="size-4" aria-hidden="true" /> {{ t("people.applications.accept") }}
        </UiButton>
      </template>
      <template v-if="noForms" #empty-actions>
        <UiButton size="sm" data-testid="applications-first-form" @click="emit('create-form')"><Plus class="size-4" aria-hidden="true" /> {{ t("people.applications.firstForm") }}</UiButton>
      </template>
      <template v-if="inbox.hasMore.value" #footer>
        <div class="flex justify-center">
          <UiButton variant="outline" :loading="inbox.loadingMore.value" data-testid="applications-more" @click="inbox.loadMore">{{ t("common.loadMore") }}</UiButton>
        </div>
      </template>
    </UiDataList>
    <ApplicationPanel v-if="charityId" :panel="panel" @changed="inbox.reload" />
  </div>
</template>
