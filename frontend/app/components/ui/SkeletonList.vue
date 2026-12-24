<script setup lang="ts">
import { Info } from "lucide-vue-next";
import { onBeforeUnmount, onMounted, ref } from "vue";

withDefaults(defineProps<{ rows?: number; variant?: "list" | "table" | "cards" }>(), { rows: 5, variant: "list" });
const { t } = useI18n();

/**
 * A load still running after 4 s says so: the connection
 * looks slow, nobody has to leave the page, the list appears here when it comes.
 */
const SLOW_AFTER_MS = 4000;
const slow = ref(false);
let timer: ReturnType<typeof setTimeout> | undefined;
onMounted(() => (timer = setTimeout(() => (slow.value = true), SLOW_AFTER_MS)));
onBeforeUnmount(() => clearTimeout(timer));
</script>

<template>
  <div role="status" :aria-label="t('common.loading')" class="skeleton-delay" data-testid="skeleton-list">
    <div v-if="variant === 'cards'" class="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
      <div v-for="i in rows" :key="i" class="space-y-3 rounded-2xl border border-border bg-card p-5">
        <div class="flex items-center gap-3">
          <UiSkeleton class="size-10 rounded-xl" />
          <div class="flex-1 space-y-2"><UiSkeleton class="h-4 w-2/3" /><UiSkeleton class="h-3 w-1/3" /></div>
        </div>
        <UiSkeleton class="h-3 w-full" />
        <UiSkeleton class="h-3 w-4/5" />
      </div>
    </div>
    <div v-else class="overflow-hidden rounded-2xl border border-border bg-card">
      <div v-if="variant === 'table'" class="flex gap-4 border-b border-border bg-muted/40 px-4 py-3">
        <UiSkeleton v-for="c in 4" :key="c" class="h-3 flex-1" />
      </div>
      <div v-for="i in rows" :key="i" class="flex items-center gap-4 border-b border-border px-4 py-3.5 last:border-0">
        <UiSkeleton v-if="variant === 'list'" class="size-9 shrink-0 rounded-lg" />
        <div class="flex-1 space-y-2">
          <UiSkeleton class="h-3.5" :class="i % 2 ? 'w-1/2' : 'w-2/3'" />
          <UiSkeleton v-if="variant === 'list'" class="h-3 w-1/4" />
        </div>
        <UiSkeleton class="h-6 w-16 rounded-full" />
      </div>
    </div>
    <p v-if="slow" class="mt-v2-12 flex items-center gap-v2-8 text-v2-body-sm text-v2-muted" data-testid="skeleton-slow">
      <Info class="size-4 shrink-0" aria-hidden="true" />{{ t("common.slowLoading") }}
    </p>
  </div>
</template>
