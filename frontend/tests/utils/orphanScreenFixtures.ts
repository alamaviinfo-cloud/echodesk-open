import { vi } from "vitest";
import { defineComponent, h, ref } from "vue";
import EmptyState from "~/components/EmptyState.vue";
import UiBadge from "~/components/ui/Badge.vue";
import UiCheckboxGroup from "~/components/ui/CheckboxGroup.vue";
import UiErrorState from "~/components/ui/ErrorState.vue";
import UiFormField from "~/components/ui/FormField.vue";
import UiInput from "~/components/ui/Input.vue";
import UiLabel from "~/components/ui/Label.vue";
import UiSection from "~/components/ui/Section.vue";
import UiSelect from "~/components/ui/Select.vue";
import UiSkeleton from "~/components/ui/Skeleton.vue";
import UiSkeletonList from "~/components/ui/SkeletonList.vue";
import UiStatusBadge from "~/components/ui/StatusBadge.vue";
import UiSwitch from "~/components/ui/Switch.vue";
import UiTextarea from "~/components/ui/Textarea.vue";
import type { ImportBatch, ImportPreview, ImportPreviewRow, ImportResult, OrphanSettings } from "~/types/orphans";

/** Settings and import screens of child files: globals, real form parts, light stubs. Invented test data only. */

export const UiButton = defineComponent({
  props: ["disabled", "loading", "variant", "size", "type"],
  emits: ["click"],
  render() {
    return h("button", { type: this.type ?? "button", disabled: this.disabled || this.loading, onClick: (e: Event) => this.$emit("click", e) }, this.$slots.default?.());
  },
});

/** Picking a file = clicking the stub; the file is `globalThis.__orphanFile`. */
export const UiFileUpload = defineComponent({
  props: ["modelValue", "accept", "maxSizeMb", "disabled", "placeholder"],
  emits: ["update:modelValue", "error"],
  render() {
    const g = globalThis as unknown as { __orphanFile?: File };
    return h("button", { type: "button", "data-file": this.modelValue?.name ?? "", onClick: () => this.$emit("update:modelValue", g.__orphanFile ?? null) });
  },
});

export const NuxtLink = defineComponent({
  props: ["to"],
  render() {
    const to = this.to as string | { path: string; query?: Record<string, string> };
    const href = typeof to === "string" ? to : `${to.path}?${new URLSearchParams(to.query).toString()}`;
    return h("a", { href }, this.$slots.default?.());
  },
});

export const orphanStubs = { UiButton, UiFileUpload, NuxtLink, UiSpinner: true, UiCard: true };
export const orphanComponents = {
  EmptyState, UiBadge, UiCheckboxGroup, UiErrorState, UiFormField, UiInput, UiLabel, UiSection, UiSelect, UiSkeleton, UiSkeletonList,
  UiStatusBadge, UiSwitch, UiTextarea,
};
export const mountOptions = { global: { stubs: orphanStubs, components: orphanComponents } };

export interface OrphanNuxt {
  api: {
    get: ReturnType<typeof vi.fn>;
    put: ReturnType<typeof vi.fn>;
    post: ReturnType<typeof vi.fn>;
    upload: ReturnType<typeof vi.fn>;
    download: ReturnType<typeof vi.fn>;
    resolveError: (err: unknown) => string;
  };
  toast: { success: ReturnType<typeof vi.fn>; error: ReturnType<typeof vi.fn> };
  confirm: ReturnType<typeof vi.fn>;
}

/** useApi / useCharity / useToast / useConfirm / useI18n (keys with their params) as globals. */
export function stubOrphanNuxt(permissions: string[] = [], charityId = "c-1"): OrphanNuxt {
  const api = {
    get: vi.fn(),
    put: vi.fn(),
    post: vi.fn(),
    upload: vi.fn(),
    download: vi.fn(() => Promise.resolve()),
    resolveError: (err: unknown) => String((err as { detail?: unknown } | null)?.detail ?? "error"),
  };
  const toast = { success: vi.fn(), error: vi.fn() };
  const confirm = vi.fn(() => Promise.resolve(true));
  const perms = new Set(permissions);
  const g = globalThis as Record<string, unknown>;
  g.useApi = () => api;
  g.useToast = () => toast;
  g.useConfirm = () => ({ confirm });
  g.useCharity = () => ({ current: ref({ id: charityId }), hasPermission: (p: string) => perms.has(p) });
  g.usePageTitle = () => {};
  g.useI18n = () => ({
    t: (key: string, params?: Record<string, unknown>) => (params ? `${key}:${JSON.stringify(params)}` : key),
    te: (key: string) => !key.endsWith(".unknown_code"),
    locale: ref("tr"),
  });
  return { api, toast, confirm };
}

export function makeSettings(overrides: Partial<OrphanSettings> = {}): OrphanSettings {
  return {
    accepted_classes: ["paternal", "maternal", "double", "father_missing", "both_missing", "abandoned"],
    intake_min_age: 0,
    intake_max_age: 14,
    exit_age: 18,
    exit_at_school_year_end: true,
    school_year_end_month: 6,
    school_year_end_day: 30,
    fiqh_age_limit: null,
    fiqh_note: "Not a religious ruling.",
    file_prefix: "YT",
    visit_interval_months: 6,
    score_weights: { orphanhood: 30, financial: 30, family_size: 15, housing: 15, health_education: 10 },
    waiting_points_per_month: 2,
    waiting_points_max: 20,
    reassessment_interval_months: 12,
    next_file_number: 42,
    updated_at: null,
    ...overrides,
  };
}

export function makeRow(overrides: Partial<ImportPreviewRow> = {}): ImportPreviewRow {
  return {
    row: 2,
    values: { first_name: "Deniz", last_name: "Örnek", date_of_birth: "2016-03-14", household_ref: "A-1", father_status: "deceased" },
    hidden: [],
    errors: [],
    warnings: [],
    duplicate: null,
    existing_household: false,
    action: "create",
    changes: [],
    ...overrides,
  };
}

export function makePreview(overrides: Partial<ImportPreview> = {}): ImportPreview {
  const rows = overrides.rows ?? [
    makeRow(),
    makeRow({ row: 3, values: { first_name: "", last_name: "Örnek" }, errors: [{ field: "first_name", code: "required" }] }),
    makeRow({ row: 4, values: { first_name: "Deniz", last_name: "Örnek" }, duplicate: { source: "file", by: ["name"], row: 2 } }),
  ];
  return {
    file_name: "liste.xlsx",
    columns: [
      { index: 0, header: "Ad", field: "first_name", auto: true, samples: ["Deniz"], samples_hidden: false },
      { index: 1, header: "Soyad", field: "last_name", auto: true, samples: ["Örnek"], samples_hidden: false },
      { index: 2, header: "Hane kodu", field: "household_ref", auto: true, samples: ["A-1"], samples_hidden: false },
      { index: 3, header: "Not", field: null, auto: false, samples: [], samples_hidden: false },
    ],
    fields: [
      { key: "first_name", required: true, sensitive: false },
      { key: "last_name", required: true, sensitive: false },
      { key: "household_ref", required: false, sensitive: false },
      { key: "date_of_birth", required: false, sensitive: false },
      { key: "father_status", required: false, sensitive: false },
      { key: "id_number", required: false, sensitive: true },
    ],
    missing_required: [],
    identity_allowed: false,
    on_existing: "skip",
    rows,
    summary: { total: 3, valid: 1, errors: 1, duplicates_existing: 0, duplicates_in_file: 1, households: 1, to_create: 1, to_update: 0, unchanged: 0 },
    ...overrides,
  };
}

export function makeResult(overrides: Partial<ImportResult> = {}): ImportResult {
  return {
    created: 1,
    updated: 0,
    unchanged: 0,
    on_existing: "skip",
    skipped: 1,
    failed: 1,
    total: 3,
    dry_run: true,
    import_id: null,
    open_items: 0,
    rows: [
      { row: 2, result: "created", name: "Deniz Örnek", errors: [] },
      { row: 3, result: "failed", name: "Örnek", errors: [{ field: "first_name", code: "required" }] },
      { row: 4, result: "skipped", name: "Deniz Örnek", errors: [], duplicate: { source: "file", by: ["name"], row: 2 } },
    ],
    ...overrides,
  };
}

export function makeBatch(overrides: Partial<ImportBatch> = {}): ImportBatch {
  return {
    id: "b-1",
    file_name: "liste.xlsx",
    total: 3,
    created: 2,
    skipped: 1,
    failed: 0,
    updated: 0,
    unchanged: 0,
    state: "done",
    rollbackable: true,
    created_by: { id: "u-1", name: "Ayla Deneme" },
    created_at: "2026-11-30T10:00:00Z",
    rolled_back_at: null,
    ...overrides,
  };
}
