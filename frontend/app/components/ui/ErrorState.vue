<script setup lang="ts">
import { CloudOff, RotateCw } from "lucide-vue-next";

withDefaults(
  defineProps<{
    title?: string;
    message?: string;
    /** Inline variant for a section inside a page. */
    compact?: boolean;
    retrying?: boolean;
  }>(),
  { compact: false, retrying: false },
);

const emit = defineEmits<{ retry: [] }>();
const { t } = useI18n();
</script>

<template>
  <div
    role="alert"
    data-testid="error-state"
    :class="compact
      ? 'flex flex-wrap items-center gap-3 rounded-xl border border-danger-border bg-danger-surface/60 px-4 py-3 text-sm'
      : 'rounded-2xl border border-border bg-card px-6 py-10 text-center'"
  >
    <div
      :class="compact ? 'grid size-8 shrink-0 place-items-center rounded-full bg-danger-surface text-danger' : 'mx-auto mb-3 grid size-12 place-items-center rounded-full bg-danger-surface text-danger'"
      aria-hidden="true"
    >
      <CloudOff :class="compact ? 'size-4' : 'size-6'" />
    </div>
    <div :class="compact ? 'min-w-0 flex-1' : ''">
      <p class="font-medium text-foreground">{{ title || t("common.loadFailed") }}</p>
      <p v-if="message" class="mt-0.5 text-sm text-muted-foreground">{{ message }}</p>
    </div>
    <div :class="compact ? '' : 'mt-4 flex justify-center'">
      <UiButton
        :size="compact ? 'sm' : 'default'"
        variant="outline"
        class="min-h-11 sm:min-h-0"
        :loading="retrying"
        data-testid="error-retry"
        @click="emit('retry')"
      >
        <RotateCw v-if="!retrying" class="size-4" />
        {{ t("common.retry") }}
      </UiButton>
    </div>
  </div>
</template>
