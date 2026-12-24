<script setup lang="ts">
import { useCommandPalettePages } from "~/composables/useCommandPalettePages";
import CamCommandPalette from "~/components/layout/CamCommandPalette.vue";
import type { PaletteEntry, PaletteSection } from "~/utils/commandPalette";
import { fold } from "~/utils/fold";
import { visibleQuickActions } from "~/utils/quickActions";
import {
  settingsDescriptionKey, settingsKeywordsKey, settingsLabelKey, visibleSettingsSections, type SettingsPaletteRow,
} from "~/utils/settingsDirectory";

/** ⌘K / Ctrl+K: the app's pages with the Settings sections, and the "+" sheet's actions. */
const { t, te } = useI18n();
const router = useRouter();
const { open, hide } = useCommandPalette();
const { access } = usePageAccess();

const query = ref("");
const activeIndex = ref(0);
const openedBy = ref<"key" | "pointer">("pointer");

const settingsRows = computed<SettingsPaletteRow[]>(() =>
  visibleSettingsSections(access).map((section) => {
    const words = settingsKeywordsKey(section.id);
    return {
      key: `settings-${section.id}`,
      label: t(settingsLabelKey(section.id)),
      detail: t("settings.title"),
      to: section.to,
      icon: section.icon,
      words: `${t(settingsDescriptionKey(section.id))} ${te(words) ? t(words) : ""}`,
    };
  }),
);
const pages = useCommandPalettePages(query, settingsRows, go);
const actions = computed<PaletteEntry[]>(() => {
  const q = fold(query.value.trim());
  return visibleQuickActions(access)
    .map((action) => ({ action, label: t(action.labelKey), hint: t(action.hintKey) }))
    .filter(({ label, hint }) => !q || fold(`${label} ${hint}`).includes(q))
    .map(({ action, label, hint }) => ({ key: `action-${action.key}`, label, detail: hint, icon: action.icon, run: () => go(action.to) }));
});

const sections = computed<PaletteSection[]>(() => {
  // Closed, it computes nothing: the rows would otherwise follow every permission and module change.
  if (!open.value) return [];
  const all: PaletteSection[] = [
    { key: "pages", items: pages.value },
    { key: "actions", items: actions.value },
  ];
  return all.filter((section) => section.items.length > 0);
});
const results = computed(() => sections.value.flatMap((section) => section.items));

/**
 * The highlighted row is kept by its key: the list recomputes when the page's rows change, and Enter must still open the row the person moved to. A new query starts again at the top.
 */
const activeKey = ref<string | null>(null);
function setActive(index: number) {
  activeIndex.value = index;
  activeKey.value = results.value[index]?.key ?? null;
}
let shownFor = query.value;
watch(results, (list) => {
  const sameQuery = shownFor === query.value;
  shownFor = query.value;
  const kept = sameQuery && activeKey.value !== null ? list.findIndex((entry) => entry.key === activeKey.value) : -1;
  setActive(kept >= 0 ? kept : 0);
});
watch(open, (value) => {
  if (value) query.value = "";
  else openedBy.value = "pointer";
});

function go(to: string) {
  hide();
  void router.push(to);
}

function onKeydown(event: KeyboardEvent) {
  const count = results.value.length;
  if (!count) return;
  if (event.key === "ArrowDown") setActive((activeIndex.value + 1) % count);
  else if (event.key === "ArrowUp") setActive((activeIndex.value - 1 + count) % count);
  else if (event.key === "Enter") results.value[activeIndex.value]?.run();
  else return;
  event.preventDefault();
  void nextTick(() => document.getElementById(`cmd-${activeIndex.value}`)?.scrollIntoView({ block: "nearest" }));
}

function onGlobalKey(event: KeyboardEvent) {
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    if (!open.value) openedBy.value = "key";
    open.value = !open.value;
  }
}

onMounted(() => document.addEventListener("keydown", onGlobalKey));
onBeforeUnmount(() => document.removeEventListener("keydown", onGlobalKey));
</script>

<template>
  <CamCommandPalette
    v-model:query="query"
    v-bind="{ open, sections, activeIndex, openedBy }"
    @close="hide"
    @navigate="onKeydown"
    @hover="setActive"
  />
</template>
