<script setup lang="ts">
import { AlarmClock, Search } from "lucide-vue-next";

const search = defineModel<string>("search", { required: true });
const expiringOnly = defineModel<boolean>("expiring", { required: true });

const { t } = useI18n();
</script>

<template>
  <div class="mb-4 flex flex-wrap items-center gap-2">
    <div class="relative min-w-[12rem] max-w-sm flex-1">
      <Search class="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-500" aria-hidden="true" />
      <UiInput
        v-model="search"
        type="search"
        class="pl-9"
        :placeholder="t('files.search')"
        :aria-label="t('files.search')"
        data-testid="file-search"
      />
    </div>
    <button
      type="button"
      data-testid="expiring-toggle"
      class="inline-flex h-10 items-center gap-1.5 rounded-lg border px-3 text-sm font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      :class="expiringOnly
        ? 'border-amber-300 bg-amber-50 text-amber-800'
        : 'border-input bg-background text-slate-600 hover:bg-muted'"
      :aria-pressed="expiringOnly"
      @click="expiringOnly = !expiringOnly"
    >
      <AlarmClock class="size-3.5" aria-hidden="true" /> {{ t("files.expiring") }}
    </button>
  </div>
</template>
