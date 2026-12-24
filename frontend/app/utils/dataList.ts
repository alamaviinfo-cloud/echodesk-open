/**
 * Column definitions of `UiDataList`: one definition renders a table on wide screens
 * and cards on phones. The list never sorts or filters its rows itself; it reports what the person asked for.
 */
export interface DataListColumn<Row> {
  key: string;
  label: string;
  align?: "start" | "end";
  /** Numbers and money: end-aligned, tabular figures, no wrap. */
  numeric?: boolean;
  /** Card layout: `primary` is the title, `secondary` the line under it; others show as label–value pairs. */
  role?: "primary" | "secondary";
  hideOnCard?: boolean;
  hideOnTable?: boolean;
  /** Table only: a lower-priority column hidden below this width (from `md` the table has room for about 6). */
  hideBelow?: "lg" | "xl";
  sortable?: boolean;
  /** The cell's value; default `row[key]`. */
  value?: (row: Row) => string | number | null | undefined;
  class?: string;
}

export interface DataListSort {
  key: string;
  dir: "asc" | "desc";
}

export type RowKey = string | number;
export type RowKeyOf<Row> = keyof Row | ((row: Row) => RowKey);

export function rowKeyOf<Row>(row: Row, rowKey: RowKeyOf<Row>): RowKey {
  if (typeof rowKey === "function") return rowKey(row);
  return row[rowKey] as unknown as RowKey;
}

export function cellValue<Row>(row: Row, column: DataListColumn<Row>): string | number | null | undefined {
  if (column.value) return column.value(row);
  const raw = (row as Record<string, unknown>)[column.key];
  if (raw === null || raw === undefined || typeof raw === "string" || typeof raw === "number") return raw;
  return String(raw);
}

/** What an empty cell shows. */
export function displayValue(value: unknown): string {
  return value === null || value === undefined || value === "" ? "—" : String(value);
}

/** The column shown as the card title and the row's link/button: the `primary` one, else the first. */
export function primaryColumn<Row>(columns: DataListColumn<Row>[]): DataListColumn<Row> | undefined {
  return columns.find((column) => column.role === "primary") ?? columns[0];
}

/** Columns of the card layout: title, lines under it, and the label–value pairs. */
export function cardColumns<Row>(columns: DataListColumn<Row>[]) {
  const primary = primaryColumn(columns);
  const shown = columns.filter((column) => !column.hideOnCard && column !== primary);
  return {
    primary,
    secondary: shown.filter((column) => column.role === "secondary"),
    pairs: shown.filter((column) => column.role !== "secondary"),
  };
}

/** A click on a sortable header: a new column sorts ascending, then descending, then the sort is off. */
export function nextSort(current: DataListSort | null | undefined, key: string): DataListSort | null {
  if (current?.key !== key) return { key, dir: "asc" };
  return current.dir === "asc" ? { key, dir: "desc" } : null;
}

export function ariaSort(current: DataListSort | null | undefined, key: string): "ascending" | "descending" | "none" {
  if (current?.key !== key) return "none";
  return current.dir === "asc" ? "ascending" : "descending";
}

/** Literal class names, so the Tailwind scan finds them. */
const HIDE_BELOW: Record<NonNullable<DataListColumn<unknown>["hideBelow"]>, string> = { lg: "hidden lg:table-cell", xl: "hidden xl:table-cell" };

export function hideBelowClass<Row>(column: DataListColumn<Row>): string {
  return column.hideBelow ? HIDE_BELOW[column.hideBelow] : "";
}

/** Table columns: `hideOnTable` ones left out, except the primary one, which carries the row's link. */
export function tableColumns<Row>(columns: DataListColumn<Row>[]): DataListColumn<Row>[] {
  const primary = primaryColumn(columns);
  return columns.filter((column) => !column.hideOnTable || column === primary);
}

export function alignClass<Row>(column: DataListColumn<Row>): string {
  const end = column.numeric || column.align === "end";
  return [end ? "text-end" : "text-start", column.numeric ? "tabular-nums whitespace-nowrap" : ""].filter(Boolean).join(" ");
}

/** Selection after toggling one row, or every shown row at once. */
export function toggleKey(selected: readonly RowKey[], key: RowKey): RowKey[] {
  return selected.includes(key) ? selected.filter((k) => k !== key) : [...selected, key];
}

export function toggleAll(selected: readonly RowKey[], shown: readonly RowKey[]): RowKey[] {
  const allOn = shown.length > 0 && shown.every((key) => selected.includes(key));
  if (allOn) return selected.filter((key) => !shown.includes(key));
  return [...selected, ...shown.filter((key) => !selected.includes(key))];
}
