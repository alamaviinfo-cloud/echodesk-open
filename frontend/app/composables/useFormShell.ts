import { computed, inject, onBeforeUnmount, onMounted, ref, shallowRef, type InjectionKey } from "vue";
import { isClient } from "~/utils/env";

/**
 * The long-form shell: `FormPage` provides a registry, each `UiSection` inside it
 * registers as a part of the form and each `UiFormField` as a field of its section. From that the page draws the
 * index on the left (filled and invalid count per section), "N fields to fix · Go to the first" in the action bar,
 * and keeps a draft of the form on this device.
 */
export interface ShellSection {
  id: string;
  title: () => string;
  el: () => HTMLElement | null;
}

export interface ShellField {
  section: string | null;
  el: () => HTMLElement | null;
  error: () => string | undefined;
  required: () => boolean;
  /** false: only its error counts (a group whose own fields are counted already). */
  countsFill?: boolean;
}

export interface FormShell {
  addSection(section: ShellSection): () => void;
  addField(field: ShellField): () => void;
}

/** `null` inside a dialog or drawer: its fields are its own form, not parts of the page's. */
export const FORM_SHELL: InjectionKey<FormShell | null> = Symbol("form-shell");
export const FORM_SHELL_SECTION: InjectionKey<string> = Symbol("form-shell-section");

/** Register a section or field with the surrounding `FormPage`, if any (outside one it does nothing). */
export function useFormShellPart(add: (shell: FormShell) => () => void) {
  const shell = inject(FORM_SHELL, null);
  if (!shell) return;
  let remove: (() => void) | null = null;
  onMounted(() => {
    remove = add(shell);
  });
  onBeforeUnmount(() => remove?.());
}

const CONTROLS = "input:not([type='hidden']), select, textarea";

/**
 * A part of a form that shows its own error outside a `UiFormField` (a picker, a roster): it counts towards
 * "N fields to fix" and the section's invalid number, and "Go to the first" can reach it.
 */
export function useFormShellError(el: () => HTMLElement | null, error: () => string | undefined) {
  const section = inject(FORM_SHELL_SECTION, null);
  useFormShellPart((shell) => shell.addField({ section, el, error, required: () => false, countsFill: false }));
}

/** A field counts as filled when its control holds a value (a choice group: something is ticked). */
export function fieldFilled(el: HTMLElement | null): boolean {
  if (!el) return false;
  const controls = Array.from(el.querySelectorAll<HTMLInputElement>(CONTROLS));
  return controls.some((c) => (c.type === "checkbox" || c.type === "radio" ? c.checked : c.value.trim() !== ""));
}

/**
 * Open the collapsible parts (`<details>`) that hold `el` or are `el`, so a field in a closed section can take the
 * cursor. Their own `toggle` handlers keep their state in step.
 */
export function revealInForm(el: HTMLElement) {
  for (let node: HTMLElement | null = el; node; node = node.parentElement?.closest("details") ?? null) {
    if (node instanceof HTMLDetailsElement && !node.open) node.open = true;
    if (node.tagName === "FORM") break;
  }
}

/** Sort parts by where they stand on the page (registration order follows mounting, not the layout). */
export function inPageOrder<T>(items: T[], el: (item: T) => HTMLElement | null): T[] {
  return [...items].sort((a, b) => {
    const x = el(a);
    const y = el(b);
    if (!x || !y || x === y) return 0;
    return x.compareDocumentPosition(y) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1;
  });
}

/** Smooth scrolling unless the person asked the system for less motion. */
export function scrollBehavior(): ScrollBehavior {
  const less = isClient && typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  return less ? "auto" : "smooth";
}

/** One line of the form's index. `done`: every required field filled and nothing invalid. */
export interface IndexEntry {
  id: string;
  title: string;
  filled: number;
  total: number;
  invalid: number;
  done: boolean;
  el: HTMLElement | null;
}

/**
 * The registry a `FormPage` provides. Filled is read from the DOM, so `touch()` after anything that may change a
 * value (input and change events, a restored draft); errors are the fields' own `error` props, so they are live.
 */
export function createFormShell() {
  const sections = shallowRef<ShellSection[]>([]);
  const fields = shallowRef<ShellField[]>([]);
  const tick = ref(0);
  const shell: FormShell = {
    addSection(section) {
      sections.value = [...sections.value, section];
      return () => void (sections.value = sections.value.filter((s) => s !== section));
    },
    addField(field) {
      fields.value = [...fields.value, field];
      return () => void (fields.value = fields.value.filter((f) => f !== field));
    },
  };

  const entries = computed<IndexEntry[]>(() => {
    void tick.value;
    return inPageOrder(sections.value, (s) => s.el()).map((section) => {
      const own = fields.value.filter((f) => f.section === section.id);
      const counted = own.filter((f) => f.countsFill !== false);
      const filled = counted.filter((f) => fieldFilled(f.el())).length;
      const invalid = own.filter((f) => !!f.error()).length;
      const required = counted.filter((f) => f.required());
      const done = required.length > 0 && !invalid && required.every((f) => fieldFilled(f.el()));
      return { id: section.id, title: section.title(), filled, total: counted.length, invalid, done, el: section.el() };
    });
  });
  const invalid = computed(() => inPageOrder(fields.value.filter((f) => !!f.error()), (f) => f.el()));

  /** Bring the first invalid field into view and put the cursor in it. */
  function focusFirstInvalid() {
    const el = invalid.value[0]?.el();
    if (!el) return;
    revealInForm(el);
    el.scrollIntoView({ block: "center", behavior: scrollBehavior() });
    el.querySelector<HTMLElement>(CONTROLS)?.focus({ preventScroll: true });
  }

  return { shell, entries, invalid, focusFirstInvalid, touch: () => void tick.value++ };
}

// ---- Draft on this device ----------------------------------------------------------------------------------------

const DRAFT_PREFIX = "echodesk:form-draft:v1:";

export interface StoredDraft {
  value: unknown;
  /** ISO time of the last change. */
  at: string;
}

/** Drafts are per person and organization: another account or charity on this device never sees them. */
export function formDraftStorageKey(userId: string, charityId: string, key: string): string {
  return `${DRAFT_PREFIX}${userId}:${charityId}:${key}`;
}

export function readFormDraft(storageKey: string): StoredDraft | null {
  if (!isClient) return null;
  try {
    const raw = JSON.parse(localStorage.getItem(storageKey) || "null") as StoredDraft | null;
    return raw && typeof raw === "object" && "value" in raw && typeof raw.at === "string" ? raw : null;
  } catch {
    return null;
  }
}

export function writeFormDraft(storageKey: string, value: unknown, at = new Date()): StoredDraft | null {
  if (!isClient) return null;
  const draft: StoredDraft = { value, at: at.toISOString() };
  try {
    localStorage.setItem(storageKey, JSON.stringify(draft));
    return draft;
  } catch {
    // Storage full or blocked (private browsing): the form still works, it only keeps no draft.
    return null;
  }
}

export function removeFormDraft(storageKey: string) {
  if (isClient) localStorage.removeItem(storageKey);
}

/** Sign-out: no form draft stays on the device. */
export function clearFormDrafts() {
  if (!isClient) return;
  for (let i = localStorage.length - 1; i >= 0; i--) {
    const key = localStorage.key(i);
    if (key?.startsWith(DRAFT_PREFIX)) localStorage.removeItem(key);
  }
}
