type Translate = (key: string) => string;
type Exists = (key: string) => boolean;

/** "next_visit" → "Next visit": the fallback when a field has no translated label. */
export function humanizeField(name: string): string {
  const text = name.replace(/_override$/, "").replace(/_/g, " ").trim();
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/** A record field's label for history and review screens (shared `fieldLabels.*`, else humanized). */
export function fieldLabel(name: string, t: Translate, te: Exists): string {
  const key = `fieldLabels.${name}`;
  return te(key) ? t(key) : humanizeField(name);
}
