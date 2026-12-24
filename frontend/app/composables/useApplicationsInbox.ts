import { computed, ref, watch, type Ref } from "vue";
import type { ApplicationKind, ApplicationPage, ApplicationStatus } from "~/types/applications";
import type { FilterModel } from "~/utils/filterBar";
import { hasVolunteerAnswerFilter, inboxFilterParams } from "~/utils/applicationFilters";
import { APPLICATION_KEY_PREFIX } from "~/utils/applicationPanel";

export interface InboxRow {
  key: string;
  id: string;
  kind: ApplicationKind;
  name: string;
  reference: string;
  status: ApplicationStatus;
  createdAt: string;
  to: string;
  /** Can be accepted right in the inbox (still new, and the person may edit that kind). */
  acceptable: boolean;
  /** The language the applicant used, and whether documents were asked for. */
  language?: string;
  documentsRequested?: boolean;
}

const PAGE = 50;
const single = (value: FilterModel[string] | undefined) => (Array.isArray(value) ? value[0] : value) || "";

/**
 * The applications of the form kinds the person may view (`GET …/applications`, one request, the backend checks each
 * kind). A kind the person may not view is never requested. Newest first.
 */
export function useApplicationsInbox(
  charityId: Ref<string | undefined>,
  filters: Ref<FilterModel>,
  kinds: Ref<ApplicationKind[]>,
  editableKinds: Ref<ApplicationKind[]>,
) {
  const api = useApi();
  const toast = useToast();
  const rows = ref<InboxRow[]>([]);
  const total = ref(0);
  const loading = ref(true);
  const loadingMore = ref(false);
  const error = ref<string | null>(null);
  let seq = 0;

  // A kind from the URL the person may not view (or an old `?kind=all`) is ignored, never asked for.
  const kind = computed(() => {
    const chosen = single(filters.value.kind) as ApplicationKind;
    return kinds.value.includes(chosen) ? chosen : "";
  });
  const status = computed(() => single(filters.value.status) as ApplicationStatus | "");
  const q = computed(() => single(filters.value.q).trim());
  /** Only volunteer applications are listed: the answer filters, the form and the CSV export apply. */
  const volunteer = computed(() => kind.value === "volunteer" || (kinds.value.length === 1 && kinds.value[0] === "volunteer"));
  const extra = computed(() => inboxFilterParams(filters.value, volunteer.value));

  /** Kind, status and search: also the CSV export's. */
  function baseParams(): [string, string][] {
    const answers = !kind.value && volunteer.value && hasVolunteerAnswerFilter(filters.value);
    const effective = kind.value || (answers ? "volunteer" : "");
    return [
      ...(effective ? [["kind", effective] as [string, string]] : []),
      ...(status.value ? [["status", status.value] as [string, string]] : []),
      ...(q.value ? [["q", q.value] as [string, string]] : []),
    ];
  }

  async function fetchPage(offset: number) {
    const params = new URLSearchParams([["offset", String(offset)], ["limit", String(PAGE)], ...baseParams(), ...extra.value]);
    const page = await api.get<ApplicationPage>(`/charities/${charityId.value}/applications?${params}`);
    const found = page.results.map<InboxRow>((row) => ({
      key: `${APPLICATION_KEY_PREFIX}${row.id}`,
      id: row.id,
      kind: row.kind,
      name: row.applicant_name || row.reference_code,
      reference: row.reference_code,
      status: row.status,
      createdAt: row.created_at,
      to: `/forms/applications/${row.id}`,
      // Only a new application is accepted from the list: a duplicate is merged on its own page (the backend refuses).
      acceptable: row.status === "new" && editableKinds.value.includes(row.kind),
      language: row.language,
      documentsRequested: row.documents_requested,
    }));
    return { rows: found, count: page.count };
  }

  async function reload() {
    if (!charityId.value) return;
    const id = ++seq;
    loading.value = true;
    try {
      const page = kinds.value.length ? await fetchPage(0) : { rows: [], count: 0 };
      if (id !== seq) return;
      rows.value = page.rows;
      total.value = page.count;
      error.value = null;
    } catch (err) {
      if (id !== seq) return;
      error.value = api.resolveError(err);
    } finally {
      if (id === seq) loading.value = false;
    }
  }

  async function loadMore() {
    const id = seq;
    loadingMore.value = true;
    try {
      const page = await fetchPage(rows.value.length);
      if (id !== seq) return;
      rows.value = [...rows.value, ...page.rows];
      total.value = page.count;
    } catch (err) {
      toast.error(api.resolveError(err));
    } finally {
      loadingMore.value = false;
    }
  }

  /** Accept: the record already exists as an applicant; this makes it active. */
  async function accept(row: InboxRow) {
    try {
      await api.post(`/charities/${charityId.value}/applications/${row.id}/accept`, { note: "" });
    } finally {
      // Also after a refusal: the application may have turned into a duplicate in the meantime.
      await reload();
    }
  }

  const extraKey = computed(() => JSON.stringify(extra.value));
  watch([charityId, kind, status, q, kinds, extraKey], () => void reload(), { immediate: true });
  const hasMore = computed(() => rows.value.length < total.value);
  return { rows, total, loading, loadingMore, error, hasMore, volunteer, baseParams, reload, loadMore, accept };
}
