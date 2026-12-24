<script setup lang="ts">
import type { QuickAction } from "~/utils/quickActions";

/** The "+" sheet: big tiles for the jobs people start from a phone (`utils/quickActions.ts`). */
defineProps<{ open: boolean; actions: QuickAction[] }>();
const emit = defineEmits<{ close: [] }>();
const { t } = useI18n();

const TONES: Record<QuickAction["tone"], string> = {
  primary: "bg-primary-50 text-primary-600",
  emerald: "bg-success-surface text-success",
  violet: "bg-violet-50 text-violet-600",
  rose: "bg-rose-50 text-rose-600",
};
</script>

<template>
  <UiActionSheet :open="open" :title="t('mobile.quick.title')" @close="emit('close')">
    <ul class="grid grid-cols-2 gap-2.5 pb-2 pt-1 sm:grid-cols-3" data-testid="quick-actions">
      <li v-for="action in actions" :key="action.key">
        <NuxtLink
          :to="action.to"
          class="flex h-full min-h-[7.5rem] w-full flex-col gap-2 rounded-2xl border border-border bg-card p-3.5 text-start transition-colors duration-150 hover:bg-muted/60 active:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          :data-testid="`quick-${action.key}`"
          @click="emit('close')"
        >
          <span class="grid size-11 place-items-center rounded-xl" :class="TONES[action.tone]" aria-hidden="true">
            <component :is="action.icon" class="size-6" />
          </span>
          <span class="text-[15px] font-semibold leading-tight text-foreground">{{ t(action.labelKey) }}</span>
          <span class="text-xs leading-snug text-muted-foreground">{{ t(action.hintKey) }}</span>
        </NuxtLink>
      </li>
    </ul>
  </UiActionSheet>
</template>
