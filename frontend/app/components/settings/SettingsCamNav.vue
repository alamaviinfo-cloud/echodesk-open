<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import { Search } from "lucide-vue-next";
import { fold } from "~/utils/fold";
import SettingsCamNavGroup from "~/components/settings/SettingsCamNavGroup.vue";
import { useSettingsRowValues } from "~/composables/settings/useSettingsRowValues";
import { isTypingTarget } from "~/utils/typingTarget";
import {
  SETTINGS_GROUPS,
  lockedSettingsSections,
  searchSettingsSections,
  settingsMatchReason,
  settingsDescriptionKey,
  settingsKeywordsKey,
  settingsLabelKey,
  visibleSettingsSections,
  type SettingsSection,
} from "~/utils/settingsDirectory";

/**
 * Settings: the section list beside the open section. The sections, rules, order and search come from
 * utils/settingsDirectory.ts, never a list of its own. Below `md` the open section sits under its row, so the list
 * stays on the page. From `md` the list is sticky and scrolls on its own (it is taller than the screen, so sticky alone
 * would not hold). "/" anywhere outside a field focuses the search and Esc in it clears it; rows say their value and
 * why they matched; locked sections follow their group's rows.
 */
const props = defineProps<{ current?: string; detail: boolean }>();
const { t, te } = useI18n();
const { access } = usePageAccess();
const value = useSettingsRowValues();

const query = ref("");
const search = ref<HTMLInputElement | null>(null);
const visible = computed(() => visibleSettingsSections(access));
const locked = computed(() => lockedSettingsSections(access));
const text = (section: SettingsSection) => {
  const words = settingsKeywordsKey(section.id);
  return `${t(settingsLabelKey(section.id))} ${t(settingsDescriptionKey(section.id))} ${te(words) ? t(words) : ""}`;
};
// The open section stays listed while a search runs: below `md` it is drawn under its own row.
const matches = computed(() =>
  searchSettingsSections(visible.value, query.value, text, fold).concat(
    visible.value.filter((section) => section.id === props.current && !searchSettingsSections([section], query.value, text, fold).length),
  ),
);
const lockedMatches = computed(() => searchSettingsSections(locked.value, query.value, text, fold));
const searching = computed(() => query.value.trim().length > 0);
const reason = (id: string) => {
  if (!searching.value) return "";
  const words = settingsKeywordsKey(id);
  return settingsMatchReason(query.value, t(settingsLabelKey(id)), te(words) ? t(words) : "", fold);
};

function onKey(event: KeyboardEvent) {
  if (event.key !== "/" || event.metaKey || event.ctrlKey || event.altKey || isTypingTarget(event.target)) return;
  event.preventDefault();
  search.value?.focus();
  search.value?.select();
}
function onSearchEscape(event: KeyboardEvent) {
  if (!query.value) return;
  // Clears the search only: the palette's or a panel's own Esc must not fire as well.
  event.stopPropagation();
  query.value = "";
}
onMounted(() => document.addEventListener("keydown", onKey));
onBeforeUnmount(() => document.removeEventListener("keydown", onKey));

const groups = computed(() =>
  SETTINGS_GROUPS.map((group) => {
    const sections = matches.value.filter((section) => section.group === group.key);
    const lockedHere = lockedMatches.value.filter((section) => section.group === group.key);
    // A collapsed group starts closed, unless a search runs or it holds the open section.
    const holdsCurrent = sections.some((section) => section.id === props.current);
    return { ...group, sections, locked: lockedHere, closed: !!group.collapsed && !searching.value && !holdsCurrent };
  }).filter((group) => group.sections.length + group.locked.length > 0),
);
</script>

<template>
  <nav :aria-label="t('settings.cam.navLabel')" class="custom-scrollbar md:sticky md:top-0 md:-m-1 md:max-h-[calc(100dvh-10rem)] md:self-start md:overflow-y-auto md:p-1" data-testid="settings-cam-nav">
    <label class="relative mb-v2-16 block">
      <span class="sr-only">{{ t("settings.directory.search") }}</span>
      <Search class="pointer-events-none absolute start-3 top-1/2 size-4 -translate-y-1/2 text-v2-muted" aria-hidden="true" />
      <input
        ref="search"
        v-model="query"
        type="search"
        maxlength="100"
        :placeholder="t('settings.directory.searchPlaceholder')"
        :aria-keyshortcuts="'/'"
        class="peer h-11 w-full rounded-v2-md border border-v2-border bg-v2-surface ps-9 pe-9 text-v2-body text-v2-text outline-none focus-visible:ring-2 focus-visible:ring-ring"
        data-testid="settings-cam-search"
        @keydown.esc="onSearchEscape"
      />
      <kbd class="pointer-events-none absolute end-3 top-1/2 -translate-y-1/2 rounded-v2-sm border border-v2-border px-v2-4 text-v2-body-sm text-v2-muted peer-focus:hidden max-md:hidden" aria-hidden="true">/</kbd>
    </label>
    <p v-if="searching && !matches.length && !lockedMatches.length" class="px-v2-12 text-v2-body-sm text-v2-muted" role="status" data-testid="settings-cam-no-match">
      {{ t("settings.directory.noMatch") }}
    </p>
    <SettingsCamNavGroup
      v-for="group in groups"
      :key="group.key"
      :group="group.key"
      :sections="group.sections"
      :locked="group.locked"
      :value="value"
      :reason="reason"
      :collapsible="!!group.collapsed"
      :closed="group.closed"
      :current="current"
    />
  </nav>
</template>
