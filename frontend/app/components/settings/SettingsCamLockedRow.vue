<script setup lang="ts">
import { computed, ref } from "vue";
import { ChevronRight, Lock } from "lucide-vue-next";
import { settingsDescriptionKey, settingsLabelKey, type SettingsSection } from "~/utils/settingsDirectory";

/** A section the person's role does not open: shown with a lock, and in place who can open it for them. */
const props = defineProps<{ section: SettingsSection }>();
const { t } = useI18n();
const open = ref(false);
const panelId = computed(() => `settings-cam-locked-${props.section.id}`);
</script>

<template>
  <li :data-testid="`settings-cam-locked-${section.id}`">
    <button
      type="button"
      class="flex min-h-11 w-full items-center gap-v2-12 rounded-v2-md px-v2-12 py-v2-8 text-start text-v2-body text-v2-muted hover:bg-v2-subtle focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      :aria-expanded="open"
      :aria-controls="panelId"
      :title="t(settingsDescriptionKey(section.id))"
      @click="open = !open"
    >
      <component :is="section.icon" class="size-4 shrink-0" aria-hidden="true" />
      <span class="min-w-0 flex-1">{{ t(settingsLabelKey(section.id)) }}</span>
      <!-- The narrow list column has no room for the words: the lock alone, its words for screen readers and on hover. -->
      <span class="inline-flex shrink-0 items-center" :title="t('settings.cam.locked.badge')">
        <Lock class="size-3.5" aria-hidden="true" />
        <span class="sr-only">{{ t("settings.cam.locked.badge") }}</span>
      </span>
      <ChevronRight class="size-4 shrink-0 transition-transform duration-150 rtl:-scale-x-100" :class="open && 'rotate-90'" aria-hidden="true" />
    </button>
    <div v-if="open" :id="panelId" class="settings-cam-inline mx-v2-12 mb-v2-8 rounded-v2-md bg-v2-subtle p-v2-12 text-v2-body-sm" data-testid="settings-cam-locked-panel">
      <p class="text-v2-text">{{ t("settings.cam.locked.note") }}</p>
    </div>
  </li>
</template>
