/**
 * The name a form control declares itself: the text of its `aria-labelledby` elements, else its `aria-label`; never a
 * wrapping `<label>`, a `value` or a browser default ("on"). Radios and checkboxes named
 * only by the label around them showed their raw codes ("yes", "intake", "on") in an accessibility tree that skips
 * that label, so they name themselves with their visible words. Also the description (`aria-describedby`).
 */
export function declaredName(control: Element): string | null {
  const ids = control.getAttribute("aria-labelledby");
  if (ids) return textOf(control, ids) || null;
  return control.getAttribute("aria-label")?.trim() || null;
}

export function declaredDescription(control: Element): string | null {
  const ids = control.getAttribute("aria-describedby");
  return ids ? textOf(control, ids) || null : null;
}

/** Every radio and checkbox under `root` with its declared name. */
export function choiceNames(root: Element): (string | null)[] {
  return [...root.querySelectorAll("input[type=radio], input[type=checkbox]")].map(declaredName);
}

function textOf(control: Element, ids: string): string {
  // A mounted component without `attachTo` is not in the document: look the ids up from its own top node.
  const root = control.getRootNode() as Document | Element;
  return ids
    .split(/\s+/)
    .filter(Boolean)
    .map((id) => root.querySelector(`[id="${id}"]`)?.textContent?.replace(/\s+/g, " ").trim() ?? "")
    .filter(Boolean)
    .join(" ");
}
