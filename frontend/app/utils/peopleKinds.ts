import { HandHeart, HandHelping, type LucideIcon } from "lucide-vue-next";
import type { Beneficiary, VolunteerListItem } from "~/types";
import type { ModuleKey } from "~/types/modules";
import { BENEFICIARY_FAMILY, VOLUNTEER_FAMILY } from "~/utils/statusFamilies";
import type { StatusFamily } from "~/utils/status";

/**
 * The people kinds of the shared people list and person card (`components/people/*`). A kind says where its records
 * come from, how a record reads as a row, its statuses and their families, who may see, add, import and export, and
 * its words.
 */
export type PeopleKindKey = "volunteer" | "beneficiary";

/** A cell: plain text or a number. */
export type PersonCell = string | number | null;

/** One record as the template shows it. */
export interface PersonRow {
  id: string;
  name: string;
  status: string;
  cells: Record<string, PersonCell>;
}

/**
 * A filter beyond search + status that a page adds to its list (its options may come from the server). `key` is the URL key; `param` is the API's name.
 */
export interface PeopleExtraFilter {
  key: string;
  param: string;
  label: string;
  type: "chips" | "select";
  options: { value: string; label: string; apiValue?: string }[];
  placeholder?: string;
  /** The API value when nothing is chosen (e.g. `archived=false`). */
  fallback?: string;
  /** A view switch (active / archive), not a filter: drawn on its own as a small segmented control beside the filter bar. */
  segment?: boolean;
}

/** The API parameters of the page's extra filters for the chosen values (URL values → API values). */
export function extraParams(extras: readonly PeopleExtraFilter[], chosen: Record<string, string | undefined>): Record<string, string> {
  const out: Record<string, string> = {};
  for (const filter of extras) {
    const option = filter.options.find((o) => o.value === chosen[filter.key]);
    const value = option ? (option.apiValue ?? option.value) : filter.fallback;
    if (value) out[filter.param] = value;
  }
  return out;
}

export interface PeopleColumn {
  key: string;
  /** i18n key of the column heading. */
  labelKey: string;
  role?: "primary" | "secondary";
  numeric?: boolean;
  hideOnCard?: boolean;
  format?: "date";
  /** Left out (table and card) while no loaded row has a value, so a column that is never filled shows no "—". */
  hideWhenEmpty?: boolean;
}

export interface PeopleKind {
  key: PeopleKindKey;
  module: ModuleKey;
  icon: LucideIcon;
  /** i18n keys: `people.kinds.<key>.*` (title, subtitle, add, empty, emptyHint, search). */
  labels: string;
  listPath: string;
  detailPath: (id: string) => string;
  /** The list endpoint under the organization. */
  endpoint: (charityId: string) => string;
  /** Query parameter names of the endpoint; `paged: false` = it returns a plain array (no count, no pages). */
  query: { search: string; status: string; extra?: Record<string, string> };
  paged: boolean;
  pageSize: number;
  statuses: readonly string[];
  /** Statuses only some people are told about; the server shows the others something else, so they get no filter for it. */
  statusPermissions?: Readonly<Record<string, string>>;
  statusLabelKey: (status: string) => string;
  family: Readonly<Record<string, StatusFamily>>;
  permissions: { view: string; create: string; import?: readonly string[]; export?: string };
  /** Export: file downloads under the organization, one button per format; `chosen` = the list's status filter and search. */
  exports?: { format: "csv" | "xlsx"; path: (charityId: string, chosen?: { status?: string; q?: string }) => string }[];
  /** The documents tab on the card: shown only with one of these permissions (the source page's document rule). */
  documents?: { permissions: readonly string[] };
  columns: PeopleColumn[];
  toRow: (raw: unknown) => PersonRow;
}

function defineKind<Raw>(kind: Omit<PeopleKind, "toRow"> & { toRow: (raw: Raw) => PersonRow }): PeopleKind {
  return { ...kind, toRow: (raw) => kind.toRow(raw as Raw) };
}

const text = (value: string | null | undefined) => value || null;

/** `path` with the non-empty `params` as its query string. */
export function withQuery(path: string, params: Record<string, string | undefined>): string {
  const query = new URLSearchParams(Object.entries(params).filter((entry): entry is [string, string] => !!entry[1])).toString();
  return query ? `${path}?${query}` : path;
}

export const PEOPLE_KINDS: Readonly<Record<PeopleKindKey, PeopleKind>> = {
  volunteer: defineKind<VolunteerListItem>({
    key: "volunteer",
    module: "volunteers",
    icon: HandHelping,
    labels: "people.kinds.volunteer",
    listPath: "/volunteers",
    detailPath: (id) => `/volunteers/${id}`,
    endpoint: (charityId) => `/charities/${charityId}/volunteers`,
    query: { search: "search", status: "status" },
    paged: true,
    pageSize: 48,
    statuses: ["applied", "under_review", "approved", "active", "inactive", "rejected", "risk", "leaved"],
    statusPermissions: { risk: "volunteers.view_risk" },
    statusLabelKey: (status) => `volunteers.status.${status}`,
    family: VOLUNTEER_FAMILY,
    permissions: { view: "volunteers.view", create: "volunteers.create", import: ["volunteers.import"], export: "volunteers.export" },
    exports: [{ format: "csv", path: (charityId) => `/charities/${charityId}/volunteers/export.csv` }],
    // The server opens a volunteer's document links only to these (apps/volunteers/sensitive.py).
    documents: { permissions: ["volunteers.view_sensitive", "volunteers.manage_documents"] },
    columns: [
      { key: "name", labelKey: "people.columns.name", role: "primary" },
      { key: "contact", labelKey: "people.columns.contact", role: "secondary" },
      { key: "status", labelKey: "people.columns.status" },
      { key: "code", labelKey: "people.columns.code", hideOnCard: true },
    ],
    toRow: (v) => ({
      id: v.id,
      name: v.full_name,
      status: v.status,
      cells: { name: v.full_name, contact: text(v.email || v.phone), status: v.status, code: v.code },
    }),
  }),
  beneficiary: defineKind<Beneficiary>({
    key: "beneficiary",
    module: "beneficiaries",
    icon: HandHeart,
    labels: "people.kinds.beneficiary",
    listPath: "/beneficiaries",
    detailPath: (id) => `/beneficiaries/${id}`,
    endpoint: (charityId) => `/charities/${charityId}/beneficiaries`,
    // `archived` comes from the page's active / archive filter (fallback false).
    query: { search: "q", status: "status" },
    paged: true,
    pageSize: 48,
    statuses: ["registered", "verified", "served", "inactive"],
    statusLabelKey: (status) => `beneficiaries.st_${status}`,
    family: BENEFICIARY_FAMILY,
    permissions: {
      view: "beneficiaries.view",
      create: "beneficiaries.create",
      import: ["beneficiaries.import", "beneficiaries.create"],
      export: "beneficiaries.export",
    },
    exports: [
      { format: "xlsx", path: (charityId) => `/charities/${charityId}/beneficiaries/export.xlsx` },
      { format: "csv", path: (charityId) => `/charities/${charityId}/beneficiaries/export.csv` },
    ],
    columns: [
      { key: "name", labelKey: "people.columns.name", role: "primary" },
      { key: "contact", labelKey: "people.columns.contact", role: "secondary" },
      { key: "status", labelKey: "people.columns.status" },
      { key: "code", labelKey: "people.columns.code", hideOnCard: true },
      { key: "age", labelKey: "people.columns.age", numeric: true, hideWhenEmpty: true },
    ],
    toRow: (b) => ({
      id: b.id,
      name: b.full_name,
      status: b.status,
      cells: { name: b.full_name, contact: text(b.phone), status: b.status, code: b.code, age: b.age },
    }),
  }),
};

/** The list endpoint's query for a filter model, the page's extra parameters and an offset. */
export function peopleQuery(
  kind: PeopleKind, filters: { q?: string; status?: string }, offset: number, extra: Record<string, string> = {},
): string {
  const params = new URLSearchParams({ ...kind.query.extra, ...extra });
  if (filters.q) params.set(kind.query.search, filters.q);
  if (filters.status) params.set(kind.query.status, filters.status);
  if (kind.paged) {
    params.set("limit", String(kind.pageSize));
    params.set("offset", String(offset));
  }
  const query = params.toString();
  return query ? `?${query}` : "";
}

export function familyOfPerson(kind: PeopleKind, status: string): StatusFamily {
  return kind.family[status] ?? "draft";
}

/** The documents tab on the kind's card: only for a kind with documents, and only with one of its source permissions. */
export function canSeeDocuments(kind: PeopleKind, hasPermission: (codename: string) => boolean): boolean {
  return (kind.documents?.permissions ?? []).some(hasPermission);
}
