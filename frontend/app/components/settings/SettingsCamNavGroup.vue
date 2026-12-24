<script setup lang="ts">
import { ChevronDown, ChevronRight } from "lucide-vue-next";
import SettingsCamLockedRow from "~/components/settings/SettingsCamLockedRow.vue";
import {
  settingsDescriptionKey,
  settingsGroupLabelKey,
  settingsLabelKey,
  type SettingsGroupKey,
  type SettingsSection,
} from "~/utils/settingsDirectory";

/**
 * One group of the settings list: its sections as rows (links), the open one marked with `aria-current` and the opaque
 * "drop" (it springs in when the open section changes). A row says its current value (`value`, else its description on
 * phones) or, while searching, why it matched (`reason`); sections the person may not open follow as locked rows. Below
 * `md` the open section is drawn in place under its row (`settings-cam-inline-<id>`, the page teleports it there).
 */
const props = defineProps<{
  group: SettingsGroupKey;
  sections: SettingsSection[];
  locked?: SettingsSection[];
  collapsible?: boolean;
  closed?: boolean;
  current?: string;
  value?: (id: string) => string;
  reason?: (id: string) => string;
}>();
const { t } = useI18n();

const open = ref(!props.closed);
// A search or the open section opens the group; when neither holds any more, a group that starts closed closes again.
watch(() => props.closed, (closed) => (open.value = !closed));
const headingId = computed(() => `settings-cam-group-${props.group}`);
const listId = computed(() => `settings-cam-group-list-${props.group}`);
</script>

<template>
  <section :aria-labelledby="headingId" class="mb-v2-16" :data-testid="`settings-cam-group-${group}`">
    <h2 :id="headingId" class="px-v2-12 pb-v2-4 text-v2-body-sm font-v2-strong text-v2-muted">
      <button
        v-if="collapsible"
        type="button"
        class="-mx-v2-4 inline-flex min-h-11 items-center gap-v2-8 rounded-v2-sm px-v2-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        :aria-expanded="open"
        :aria-controls="listId"
        :data-testid="`settings-cam-group-toggle-${group}`"
        @click="open = !open"
      >
        {{ t(settingsGroupLabelKey(group)) }}
        <ChevronDown class="size-4 transition-transform duration-150" :class="open && 'rotate-180'" aria-hidden="true" />
      </button>
      <template v-else>{{ t(settingsGroupLabelKey(group)) }}</template>
    </h2>
    <ul v-show="open" :id="listId" class="space-y-v2-4">
      <li v-for="section in sections" :key="section.id" :data-testid="`settings-cam-row-${section.id}`">
        <NuxtLink
          :to="section.id === current ? '/settings' : section.to"
          :title="t(settingsDescriptionKey(section.id))"
          :aria-current="section.id === current ? 'page' : undefined"
          class="relative flex min-h-11 items-center gap-v2-12 rounded-v2-md px-v2-12 py-v2-8 text-v2-body text-v2-text hover:bg-v2-subtle focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring aria-[current=page]:text-v2-brand-text aria-[current=page]:font-v2-strong aria-[current=page]:hover:bg-transparent"
          :data-testid="`settings-cam-section-${section.id}`"
        >
          <span v-if="section.id === current" class="settings-cam-drop absolute inset-0 rounded-v2-md bg-v2-brand-soft" aria-hidden="true" />
          <component :is="section.icon" class="relative size-4 shrink-0" aria-hidden="true" />
          <span class="relative min-w-0 flex-1">
            <span class="block">{{ t(settingsLabelKey(section.id)) }}</span>
            <span v-if="reason?.(section.id)" class="block text-v2-body-sm font-v2-regular text-v2-muted" :data-testid="`settings-cam-reason-${section.id}`">
              {{ t("settings.cam.matchReason", { word: reason?.(section.id) }) }}
            </span>
            <span v-else-if="value?.(section.id)" class="block truncate text-v2-body-sm font-v2-regular text-v2-muted" :data-testid="`settings-cam-value-${section.id}`">{{ value?.(section.id) }}</span>
            <span v-else class="block text-v2-body-sm font-v2-regular text-v2-muted md:hidden">{{ t(settingsDescriptionKey(section.id)) }}</span>
          </span>
          <ChevronRight class="relative size-4 shrink-0 text-v2-muted transition-transform duration-150 md:hidden rtl:-scale-x-100" :class="section.id === current && 'rotate-90'" aria-hidden="true" />
        </NuxtLink>
        <div v-if="section.id === current" :id="`settings-cam-inline-${section.id}`" class="md:hidden" />
      </li>
      <SettingsCamLockedRow v-for="section in locked ?? []" :key="`locked-${section.id}`" :section="section" />
    </ul>
  </section>
</template>

<style>
/* The open row's drop springs in when the section changes. */
html.cam .settings-cam-drop {
  animation: settings-cam-drop var(--cam-dur-spring) var(--cam-ease-spring) backwards;
}
@keyframes settings-cam-drop {
  from { opacity: 0; transform: scale(0.94); }
}
@media (prefers-reduced-motion: reduce) {
  html.cam .settings-cam-drop { animation: settings-cam-fade 120ms linear backwards; }
}
@keyframes settings-cam-fade {
  from { opacity: 0; }
}
</style>
