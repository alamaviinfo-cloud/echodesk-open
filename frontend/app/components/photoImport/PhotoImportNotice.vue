<script setup lang="ts">
import { computed } from "vue";
import { CircleAlert, PowerOff } from "lucide-vue-next";
import type { PhotoImportStatus } from "~/types/photoImport";

/**
 * Why nothing can be sent now: the organization's switch is off, or the server has no key for the model that reads (or the
 * month's budget is used up). Reading fails closed: it never falls back to another model or provider.
 */
const props = defineProps<{ status: PhotoImportStatus }>();
const { t } = useI18n();
const api = useApi();

const problem = computed(() => {
  if (!props.status.enabled || props.status.ai.ready) return "";
  return api.resolveError({ detail: props.status.ai.problem || "error.vision.not_configured" });
});
</script>

<template>
  <div
    v-if="!status.enabled"
    class="flex items-start gap-v2-12 rounded-v2-md border border-v2-closed-border bg-v2-closed-surface p-v2-12 text-v2-body-sm"
    data-testid="photo-import-off"
  >
    <PowerOff class="mt-0.5 size-4 shrink-0 text-v2-closed" aria-hidden="true" />
    <span>
      <span class="block font-v2-strong text-v2-strong">{{ t("errors.error.photo_import.off") }}</span>
      <span class="block text-v2-muted">{{ t(status.can_toggle ? "photoImport.notice.offCanToggle" : "photoImport.notice.offAsk") }}</span>
    </span>
  </div>
  <div
    v-else-if="problem"
    class="flex items-start gap-v2-12 rounded-v2-md border border-v2-problem-border bg-v2-problem-surface p-v2-12 text-v2-body-sm text-v2-problem"
    role="alert"
    data-testid="photo-import-not-ready"
  >
    <CircleAlert class="mt-0.5 size-4 shrink-0" aria-hidden="true" />
    <span>
      <span class="block font-v2-strong">{{ t("photoImport.notice.notReady") }}</span>
      <span class="block">{{ problem }}</span>
    </span>
  </div>
</template>
