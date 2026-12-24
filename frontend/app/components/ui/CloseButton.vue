<script setup lang="ts">
import { X } from "lucide-vue-next";
import { cn } from "~/utils/cn";
import { useCamUi } from "~/composables/useCamUi";

/** The round × of dialogs, drawers and sheets (44 px on touch screens). */
defineProps<{ class?: string }>();
const { t } = useI18n();
const cam = useCamUi();
</script>

<template>
  <button
    type="button"
    :class="cam ? cn('grid shrink-0 place-items-center cam-iconbtn cam-iconbtn--ghost cam-iconbtn--round', $props.class) : cn('grid size-9 shrink-0 place-items-center rounded-full text-muted-foreground transition-colors duration-150 hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring [@media(pointer:coarse)]:size-11', $props.class)"
    :aria-label="t('common.close')"
  >
    <X class="size-4" />
  </button>
</template>
