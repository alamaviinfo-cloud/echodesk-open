<script setup lang="ts">
import { ref } from "vue";
import type { PhotoImportStatus } from "~/types/photoImport";
import { usePhotoImport } from "~/composables/usePhotoImport";

/**
 * The organization's switch (off by default): only for holders of both `orphans.settings` and `ai.manage_keys`
 * (`can_toggle`). Turning it on is confirmed, because from then on photos of children's papers go to Claude.
 * `inline` (Cam's one status line): no box; the hint stays the switch's description for assistive technology and the
 * confirm still says what turning it on means.
 */
const props = defineProps<{ status: PhotoImportStatus; inline?: boolean }>();
const emit = defineEmits<{ changed: [status: PhotoImportStatus] }>();
const { t } = useI18n();
const toast = useToast();
const dialog = useConfirm();
const client = usePhotoImport();
const busy = ref(false);

async function change(event: Event) {
  const input = event.target as HTMLInputElement;
  const enabled = input.checked;
  if (enabled && !(await dialog.confirm({ title: t("photoImport.switch.confirmTitle"), message: t("photoImport.switch.confirm"), confirmText: t("photoImport.switch.turnOn") }))) {
    input.checked = props.status.enabled;
    return;
  }
  busy.value = true;
  try {
    emit("changed", await client.setEnabled(enabled));
    toast.success(t(enabled ? "photoImport.switch.on" : "photoImport.switch.off"));
  } catch (err) {
    input.checked = props.status.enabled;
    toast.error(client.resolveError(err));
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <label :class="inline ? 'flex items-center gap-v2-8' : 'flex items-start gap-v2-12 rounded-v2-md border border-v2-border p-v2-12'" data-testid="photo-import-switch">
    <UiSwitch
      :checked="status.enabled"
      :busy="busy"
      :disabled="busy"
      labelledby="photo-import-switch-title"
      describedby="photo-import-switch-hint"
      testid="photo-import-switch-input"
      @change="change"
    />
    <span>
      <span id="photo-import-switch-title" class="block text-v2-body-sm font-v2-strong text-v2-strong">{{ t("photoImport.switch.title") }}</span>
      <span id="photo-import-switch-hint" :class="inline ? 'sr-only' : 'block text-v2-caption text-v2-muted'">{{ t("photoImport.switch.hint") }}</span>
    </span>
  </label>
</template>
