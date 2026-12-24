

/** `next` after `rows`, without a row that moved to a later page while someone added one at the top. */
export function appendPage<T extends { id: string }>(rows: readonly T[], next: readonly T[]): T[] {
  const seen = new Set(rows.map((row) => row.id));
  return [...rows, ...next.filter((row) => !seen.has(row.id))];
}

