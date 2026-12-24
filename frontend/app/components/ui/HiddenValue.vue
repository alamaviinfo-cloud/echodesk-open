<script setup lang="ts">
import { Lock } from "lucide-vue-next";
import { useCamUi } from "~/composables/useCamUi";

// Stands in for a value the server withheld from this role (sensitive fields),
// so a hidden field never reads as an empty one ("—").
const props = defineProps<{
  /** Visible text; defaults to "Hidden". */
  label?: string;
}>();

const { t } = useI18n();
// A small "locked" pill, so a hidden value never reads as an empty one.
const cam = useCamUi();
</script>

<template>
  <span
    :class="cam ? 'inline-flex items-center gap-1 cam-hidden-value' : 'inline-flex items-center gap-1 text-xs font-medium text-muted-foreground'"
    :title="t('common.hiddenForRole')"
    data-testid="hidden-value"
  >
    <Lock class="size-3 shrink-0" aria-hidden="true" />
    <span>{{ props.label || t("common.hidden") }}</span>
    <span class="sr-only">({{ t("common.hiddenForRole") }})</span>
  </span>
</template>
