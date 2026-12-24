<script setup lang="ts">
import { computed } from "vue";
import { Lock } from "lucide-vue-next";
import { settingsLabelKey, type SettingsSection } from "~/utils/settingsDirectory";

/** An address naming a section this person cannot open says why above the list, instead of silently showing it. */
defineProps<{ section: SettingsSection }>();
const { t } = useI18n();
const charity = useCharity();
// Permissions arrive after the page: say nothing until they are known.
const known = computed(() => !!charity.permissions.value);
</script>

<template>
  <div v-if="known" class="mb-v2-16 flex items-start gap-v2-12 rounded-v2-md bg-v2-subtle p-v2-12 text-v2-body-sm" role="note" data-testid="settings-cam-closed-note">
    <Lock class="mt-0.5 size-4 shrink-0 text-v2-muted" aria-hidden="true" />
    <p class="font-v2-strong text-v2-text">{{ t("settings.cam.closed.locked", { section: t(settingsLabelKey(section.id)) }) }}</p>
  </div>
</template>
