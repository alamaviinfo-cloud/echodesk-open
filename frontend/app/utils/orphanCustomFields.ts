import type { CustomFieldTarget, CustomFieldType, CustomValue, CustomValues, OrphanCustomField } from "~/types/orphans";

/** The organization's own orphan and household fields. */

export const CUSTOM_FIELD_TYPES: readonly CustomFieldType[] = ["text", "long_text", "number", "date", "select", "multi_select", "yes_no"];
export const CUSTOM_FIELD_TARGETS: readonly CustomFieldTarget[] = ["file", "household"];
export const WITH_OPTIONS: readonly CustomFieldType[] = ["select", "multi_select"];
/** The list filter takes these (never a sensitive one: the server refuses it). */
export const FILTERABLE: readonly CustomFieldType[] = ["select", "multi_select", "yes_no"];
export const TEXT_MAX: Partial<Record<CustomFieldType, number>> = { text: 500, long_text: 5000 };

export type DraftValue = string | boolean | string[] | null;
export type CustomDraft = Record<string, DraftValue>;

type Translate = (key: string, params?: Record<string, unknown>) => string;

export function isEmpty(value: CustomValue | DraftValue | undefined): boolean {
  return value === null || value === undefined || value === "" || (Array.isArray(value) && value.length === 0);
}

/** A value as text on the file screen. */
export function displayValue(field: OrphanCustomField, value: CustomValue | undefined, t: Translate, date: (v: string) => string): string {
  if (isEmpty(value)) return "";
  if (typeof value === "boolean") return t(value ? "common.yes" : "common.no");
  if (Array.isArray(value)) return value.join(", ");
  if (field.field_type === "date" && typeof value === "string") return date(value);
  return String(value);
}

/** Fields grouped by their section, in the order the sections first appear. */
export function bySection(fields: OrphanCustomField[]): { section: string; fields: OrphanCustomField[] }[] {
  const groups = new Map<string, OrphanCustomField[]>();
  for (const field of fields) groups.set(field.section, [...(groups.get(field.section) ?? []), field]);
  return [...groups].map(([section, items]) => ({ section, fields: items }));
}

export function draftOf(fields: OrphanCustomField[], values: CustomValues): CustomDraft {
  const draft: CustomDraft = {};
  for (const field of fields) {
    const value = values[field.key];
    if (field.field_type === "multi_select") draft[field.key] = Array.isArray(value) ? [...value] : [];
    else if (field.field_type === "yes_no") draft[field.key] = typeof value === "boolean" ? value : null;
    else draft[field.key] = isEmpty(value) ? "" : String(value);
  }
  return draft;
}

function sent(field: OrphanCustomField, value: DraftValue): CustomValue {
  if (isEmpty(value)) return null;
  if (field.field_type === "text" || field.field_type === "long_text") return String(value).trim() || null;
  return value as CustomValue;
}

/** Only what changed; an emptied value is sent as null (the server removes it). */
export function customPatch(fields: OrphanCustomField[], before: CustomValues, draft: CustomDraft): CustomValues {
  const patch: CustomValues = {};
  for (const field of fields) {
    const next = sent(field, draft[field.key] ?? null);
    const old = isEmpty(before[field.key]) ? null : before[field.key];
    const nextKey = Array.isArray(next) ? next.join("\u0000") : next === null ? null : String(next);
    const oldKey = Array.isArray(old) ? old.join("\u0000") : old === null || old === undefined ? null : String(old);
    if (nextKey !== oldKey) patch[field.key] = next;
  }
  return patch;
}

/** Required fields left empty in a draft: their keys. */
export function missingRequired(fields: OrphanCustomField[], draft: CustomDraft): string[] {
  return fields.filter((f) => f.required && isEmpty(draft[f.key])).map((f) => f.key);
}

/** Options typed one per line (or comma separated) → a clean list. */
export function parseOptions(text: string): string[] {
  const items = text.split(/\n|,/).map((item) => item.trim()).filter(Boolean);
  return [...new Set(items)];
}

/** The list filter's value for a field (`key:value`), and back. */
export function filterPair(key: string, value: string): string {
  return `${key}:${value}`;
}

export function filterValue(pairs: string[] | undefined, key: string): string {
  const pair = (pairs ?? []).find((item) => item.startsWith(`${key}:`));
  return pair ? pair.slice(key.length + 1) : "";
}

export function withFilter(pairs: string[] | undefined, key: string, value: string): string[] {
  const rest = (pairs ?? []).filter((item) => !item.startsWith(`${key}:`));
  return value ? [...rest, filterPair(key, value)] : rest;
}
