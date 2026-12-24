<script setup lang="ts">
import { computed, ref, watch } from "vue";
import type { PhotoImportMode } from "~/types/photoImport";
import { usePhotoImport } from "~/composables/usePhotoImport";
import { PHOTO_IMPORT_ICON, PHOTO_IMPORT_PATH } from "~/utils/photoImport";

/**
 * The link to the photo import beside a table import (orphan files: list mode; household assessments: form mode). Shown to
 * whoever may use that mode while the organization's switch is on, and to whoever may turn the switch on (so the
 * page that explains it can be found). Asks the server once; any refusal hides it.
 */
const props = defineProps<{ mode: Extract<PhotoImportMode, "form" | "list"> }>();
const { t } = useI18n();
const charity = useCharity();
const modules = useModules();
const client = usePhotoImport();

const MODE_PERMISSIONS: Record<"form" | "list", string> = { form: "assessments.manage", list: "orphans.import" };
const mayAsk = computed(() =>
  modules.hasModule("orphans") && (charity.hasPermission(MODE_PERMISSIONS[props.mode]) || charity.hasPermission("orphans.settings")));
const shown = ref(false);
// Tenant: only the newest question answers, so another organization's status never shows or hides the link.
let asked = 0;

watch(() => [charity.current.value?.id, mayAsk.value] as const, async ([id, may]) => {
  const mine = ++asked;
  shown.value = false;
  if (!id || !may) return;
  try {
    const status = await client.status();
    if (mine === asked) shown.value = (status.enabled && status.modes[props.mode]) || status.can_toggle;
  } catch {
    if (mine === asked) shown.value = false;
  }
}, { immediate: true });
</script>

<template>
  <NuxtLink
    v-if="shown"
    :to="{ path: PHOTO_IMPORT_PATH, query: { mode } }"
    class="inline-flex h-9 items-center gap-v2-8 rounded-v2-md border border-v2-border bg-v2-surface px-v2-12 text-v2-body-sm font-v2-strong text-v2-text hover:bg-v2-subtle"
    :data-testid="`photo-import-entry-${mode}`"
  >
    <component :is="PHOTO_IMPORT_ICON" class="size-4" aria-hidden="true" /> {{ t("photoImport.entry") }}
  </NuxtLink>
</template>
