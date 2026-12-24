<script setup lang="ts">
// While an upload request is out, the server is also checking the file for viruses (every upload is
// scanned before it is stored), so a slow upload says so. The live region stays mounted for screen readers.
defineProps<{ active: boolean }>();

const { t } = useI18n();
</script>

<template>
  <p role="status" aria-live="polite" class="text-xs text-muted-foreground" data-testid="upload-scan-note">
    <span v-if="active" class="inline-flex items-center gap-1.5">
      <UiSpinner class="size-3.5 shrink-0" />
      {{ t("uploads.scanning") }}
    </span>
  </p>
</template>
