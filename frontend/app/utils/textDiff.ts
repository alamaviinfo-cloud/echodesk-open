export interface DiffSegment {
  type: "same" | "added" | "removed";
  text: string;
}

/** Word-level tokens that keep their whitespace, so joining them gives the text back. */
function tokens(text: string): string[] {
  return text.match(/\s+|[^\s]+/g) ?? [];
}

// Beyond this many token pairs the LCS table gets too big for the browser; fall back to before/after.
const MAX_CELLS = 400_000;

function merge(segments: DiffSegment[], type: DiffSegment["type"], text: string): void {
  const last = segments[segments.length - 1];
  if (last && last.type === type) last.text += text;
  else segments.push({ type, text });
}

/**
 * What changed between two texts, word by word (longest common subsequence).
 * Very long texts are shown as "all removed, all added" rather than freezing the page.
 */
export function diffWords(before: string, after: string): DiffSegment[] {
  const a = tokens(before ?? "");
  const b = tokens(after ?? "");
  if (a.length * b.length > MAX_CELLS) {
    const out: DiffSegment[] = [];
    if (before) out.push({ type: "removed", text: before });
    if (after) out.push({ type: "added", text: after });
    return out;
  }
  const rows = a.length + 1;
  const cols = b.length + 1;
  const table = new Uint32Array(rows * cols);
  for (let i = a.length - 1; i >= 0; i--) {
    for (let j = b.length - 1; j >= 0; j--) {
      table[i * cols + j] = a[i] === b[j] ? table[(i + 1) * cols + j + 1]! + 1 : Math.max(table[(i + 1) * cols + j]!, table[i * cols + j + 1]!);
    }
  }
  const segments: DiffSegment[] = [];
  let i = 0;
  let j = 0;
  while (i < a.length && j < b.length) {
    if (a[i] === b[j]) {
      merge(segments, "same", a[i]!);
      i++;
      j++;
    } else if (table[(i + 1) * cols + j]! >= table[i * cols + j + 1]!) {
      merge(segments, "removed", a[i++]!);
    } else {
      merge(segments, "added", b[j++]!);
    }
  }
  while (i < a.length) merge(segments, "removed", a[i++]!);
  while (j < b.length) merge(segments, "added", b[j++]!);
  return segments;
}

/** Long prose is shown as a diff; short values as plain before → after. */
export function isLongText(value: unknown): boolean {
  return typeof value === "string" && (value.length > 80 || value.includes("\n"));
}
