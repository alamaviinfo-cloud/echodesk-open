import { computed, shallowRef, type ComputedRef, type InjectionKey, type Ref } from "vue";

/**
 * The glass design's single-primary rule: a page header shows one visually primary action; every
 * other primary-variant `UiButton` in it draws calm (outline). Only the look changes: every action stays rendered,
 * enabled and in its place, for the same people. `PageHeader` and `UiActionBar` own a group; `UiButton` joins it.
 */
export interface PrimaryEntry {
  id: number;
  /** Inside the action `UiActionBar`'s `primary` prefers (the one that also stays on phones). */
  preferred: () => boolean;
  /** Whether the button is a primary-variant button right now. */
  candidate: () => boolean;
  el: () => Element | null;
}

export interface PrimaryGroup {
  register(entry: PrimaryEntry): () => void;
  /** The id of the one button drawn as primary, or null when the header has none. */
  winner: ComputedRef<number | null>;
  /** The other primary buttons of the header: they draw calm. */
  calm: ComputedRef<ReadonlySet<number>>;
}

export const PRIMARY_GROUP_KEY: InjectionKey<PrimaryGroup> = Symbol("cam-primary-group");
/** True inside the action a `UiActionBar` prefers. */
export const PREFER_PRIMARY_KEY: InjectionKey<Readonly<Ref<boolean>>> = Symbol("cam-prefer-primary");

let nextId = 0;
export const primaryEntryId = () => ++nextId;

function byDocumentOrder(a: PrimaryEntry, b: PrimaryEntry): number {
  const ea = a.el();
  const eb = b.el();
  if (!ea || !eb) return 0;
  return ea.compareDocumentPosition(eb) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1;
}

/**
 * The preferred action wins; otherwise the first primary button in document order (the one `UiActionBar` keeps on
 * phones without a `primary`). Buttons outside `root` (a dialog an action teleports to the body) never count.
 */
export function createPrimaryGroup(root: Ref<Element | null>): PrimaryGroup {
  const entries = shallowRef<PrimaryEntry[]>([]);
  const inside = computed(() => {
    const box = root.value;
    return entries.value.filter((entry) => {
      const el = entry.el();
      return entry.candidate() && !!el && !!box && box.contains(el);
    });
  });
  const winner = computed(() => {
    const preferred = inside.value.filter((entry) => entry.preferred());
    const pool = preferred.length ? preferred : inside.value;
    return [...pool].sort(byDocumentOrder)[0]?.id ?? null;
  });
  const calm = computed(() => new Set(inside.value.filter((entry) => entry.id !== winner.value).map((entry) => entry.id)));
  return {
    winner,
    calm,
    register(entry) {
      entries.value = [...entries.value, entry];
      return () => (entries.value = entries.value.filter((item) => item.id !== entry.id));
    },
  };
}
