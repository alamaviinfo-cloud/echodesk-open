<script setup lang="ts">
import { onBeforeUnmount } from "vue";
import { Search } from "lucide-vue-next";

// Record-name search that commits its (trimmed) text ~300 ms after typing stops;
// an outside change (e.g. "Clear filters") replaces the text and drops a pending commit.
const query = defineModel<string>({ required: true });

const { t } = useI18n();
const text = ref(query.value);
let timer: ReturnType<typeof setTimeout> | null = null;

function cancel() {
  if (timer) clearTimeout(timer);
  timer = null;
}

function onInput(value: string) {
  text.value = value;
  cancel();
  timer = setTimeout(() => {
    timer = null;
    query.value = value.trim();
  }, 300);
}

watch(query, (value) => {
  if (value === text.value.trim()) return;
  cancel();
  text.value = value;
});
onBeforeUnmount(cancel);
</script>

<template>
  <div class="relative w-full sm:max-w-xs">
    <Search class="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-500" aria-hidden="true" />
    <UiInput
      :model-value="text"
      type="search"
      class="pl-9"
      :placeholder="t('history.filters.search')"
      :aria-label="t('history.filters.search')"
      data-testid="history-search"
      @update:model-value="onInput"
    />
  </div>
</template>
