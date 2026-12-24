<script setup lang="ts">
import { cn } from "~/utils/cn";
import { useCamUi } from "~/composables/useCamUi";
defineProps<{ class?: string; label?: string }>();
const { t } = useI18n();
const cam = useCamUi();
</script>

<template>
  <span
    role="status"
    :aria-label="label || t('common.loading')"
    :class="cam ? cn('inline-block cam-spinner', $props.class) : cn('inline-block size-5 animate-spin rounded-full border-2 border-current border-t-transparent text-muted-foreground', $props.class)"
  />
</template>
