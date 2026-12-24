import { defineComponent, h, type PropType } from "vue";
import type { DataListColumn } from "~/utils/dataList";
import type { PhotoImportDraft, PhotoImportField, PhotoImportGroup, PhotoImportStatus } from "~/types/photoImport";

/** Photo import test data: invented people and values only, no real photos. */
export function makeField(overrides: Partial<PhotoImportField> = {}): PhotoImportField {
  return { key: "first_name", value: "Deniz", page: 1, box: [0.1, 0.2, 0.3, 0.25], unsure: false, confirmed: false, edited: false, sensitive: false, hidden: false, ...overrides };
}

export function makeGroup(overrides: Partial<PhotoImportGroup> = {}): PhotoImportGroup {
  return { id: "g-1", kind: "child", fields: [makeField()], validation: { errors: [], warnings: [], duplicate: null }, ...overrides };
}

export function makeStatus(overrides: Partial<PhotoImportStatus> = {}): PhotoImportStatus {
  return {
    enabled: true,
    can_toggle: false,
    can_view_log: false,
    modes: { form: true, list: true, document: false },
    ai: { ready: true, problem: null, model: "claude-opus-5-5" },
    limits: {
      pages_per_upload: 20, max_file_mb: 20, max_upload_mb: 80, pages_per_day: 200, pages_today: 3, monthly_cap_usd: "20.00", month_spend_usd: "1.23", retention_days: 30,
    },
    ...overrides,
  };
}

export function makeDraft(overrides: Partial<PhotoImportDraft> = {}): PhotoImportDraft {
  return {
    id: "d-1",
    upload_id: "u-1",
    mode: "list",
    status: "ready",
    error_code: null,
    page_count: 2,
    group_count: 2,
    unsure_left: 1,
    created_at: "2026-12-10T09:00:00Z",
    read_at: "2026-12-10T09:01:00Z",
    expires_at: "2027-01-09T09:00:00Z",
    round: null,
    orphan: null,
    doc_type: "",
    preview_url: "",
    pages: [
      { id: "p-1", number: 1, width: 1000, height: 1400, url: "https://files.test/p1.jpg", preview_url: "" },
      { id: "p-2", number: 2, width: 1000, height: 1400, url: "https://files.test/p2.jpg", preview_url: "" },
    ],
    matches_type: true,
    groups: [
      makeGroup({ fields: [makeField({ unsure: true }), makeField({ key: "father_status", value: "deceased", page: 2, box: null })] }),
      makeGroup({ id: "g-2", fields: [makeField({ value: "Derya", page: null })] }),
    ],
    validation: { errors: [], warnings: [] },
    status_rule: { enters_as: "candidate", keeps_status: false },
    schema: {
      child: [
        { key: "first_name", type: "text", choices: null, sensitive: false },
        { key: "father_status", type: "choice", choices: ["alive", "deceased", "missing"], sensitive: false },
        { key: "date_of_birth", type: "date", choices: null, sensitive: false },
      ],
    },
    result: null,
    ...overrides,
  };
}

// ── screen stubs (light; the form parts are the real ones from orphanScreenFixtures) ──

export const PageHeader = defineComponent({
  props: ["title", "description"],
  render() {
    return h("header", [h("h1", this.title), h("p", { "data-testid": "page-description" }, this.description), this.$slots.actions?.()]);
  },
});

export const UiIconButton = defineComponent({
  props: ["label", "disabled", "size", "variant"],
  emits: ["click"],
  render() {
    return h("button", { type: "button", "aria-label": this.label, disabled: this.disabled, onClick: (e: Event) => this.$emit("click", e) }, this.$slots.default?.());
  },
});

export const UiTabs = defineComponent({
  props: { modelValue: String, tabs: Array as PropType<{ key: string; label: string }[]> },
  emits: ["update:modelValue"],
  render() {
    return h("nav", (this.tabs ?? []).map((tab) => h("button", { type: "button", "data-testid": `tab-${tab.key}`, onClick: () => this.$emit("update:modelValue", tab.key) }, tab.label)));
  },
});

/** Rows as plain lines: each cell is its column's value or its `cell-<key>` slot; empty → the empty title. */
export const UiDataList = defineComponent({
  props: {
    rows: { type: Array as PropType<Record<string, unknown>[]>, default: () => [] },
    columns: { type: Array as PropType<DataListColumn<Record<string, unknown>>[]>, default: () => [] },
    rowTo: Function as PropType<(row: Record<string, unknown>) => string>,
    emptyTitle: String,
    filteredTitle: String,
    filtered: Boolean,
    loading: Boolean,
    error: [String, Boolean, null] as PropType<string | boolean | null>,
  },
  render() {
    if (this.loading) return h("p", { "data-testid": "list-loading" });
    if (this.error) return h("p", { "data-testid": "list-error" }, String(this.error));
    if (!this.rows.length) return h("p", { "data-testid": "list-empty" }, this.filtered ? this.filteredTitle : this.emptyTitle);
    const cell = (row: Record<string, unknown>, column: DataListColumn<Record<string, unknown>>) =>
      this.$slots[`cell-${column.key}`]?.({ row }) ?? String(column.value ? column.value(row) ?? "" : row[column.key] ?? "");
    const line = (row: Record<string, unknown>) =>
      h("li", { "data-testid": `row-${String(row.id)}`, "data-to": this.rowTo?.(row) ?? "" }, this.columns.map((column) => h("span", { "data-col": column.key }, cell(row, column))));
    return h("ul", this.rows.map(line));
  },
});

export const photoImportStubs = { PageHeader, UiIconButton, UiTabs, UiDataList, OrphanStepUpModal: true, UiSkeletonList: true };
