<script setup lang="ts">
import { ChevronDown, ChevronUp } from "lucide-vue-next";
import UiCloseButton from "~/components/ui/CloseButton.vue";
import UiIconButton from "~/components/ui/IconButton.vue";
import type { RecordPanel } from "~/composables/useRecordPanel";

/**
 * The glass header strip of a glass drawer: title, the record arrows of a `useRecordPanel` (↑/↓), ×. The arrows are
 * `aria-disabled` at the ends, not `disabled`, so a focused arrow keeps focus when the last record is reached.
 */
defineProps<{ titleId: string; title?: string; panel?: RecordPanel }>();
const emit = defineEmits<{ close: [] }>();
const { t } = useI18n();
// A held Enter repeats the arrow's click: like a held ↑/↓ it must not run through the list (one read per step).
function holdOnce(event: KeyboardEvent) {
  if (event.repeat) event.preventDefault();
}
</script>

<template>
  <!-- role="none": a dialog's header is not the page's banner landmark (axe). -->
  <header role="none" class="cam-panel-head cam-glass cam-glass--dense">
    <h2 :id="titleId" class="min-w-0 flex-1 truncate text-v2-title-sm font-v2-strong text-v2-strong">{{ title }}</h2>
    <div class="flex shrink-0 items-center gap-v2-4">
      <template v-if="panel">
        <UiIconButton :label="t('ui.panel.previous')" :aria-disabled="!panel.prevId.value || undefined" class="aria-disabled:cursor-default aria-disabled:opacity-40" data-testid="panel-prev" @keydown.enter="holdOnce" @click="panel.step(-1)">
          <ChevronUp class="size-4" aria-hidden="true" />
        </UiIconButton>
        <UiIconButton :label="t('ui.panel.next')" :aria-disabled="!panel.nextId.value || undefined" class="aria-disabled:cursor-default aria-disabled:opacity-40" data-testid="panel-next" @keydown.enter="holdOnce" @click="panel.step(1)">
          <ChevronDown class="size-4" aria-hidden="true" />
        </UiIconButton>
      </template>
      <UiCloseButton data-testid="drawer-close" @click="emit('close')" />
    </div>
  </header>
</template>
