<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from "vue";
import { Search } from "lucide-vue-next";
import type { OrphanRow } from "~/types/orphans";
import type { PhotoImportOrphanRef } from "~/types/photoImport";
import { useOrphans } from "~/composables/useOrphans";

/**
 * The file a document belongs to, picked by the person before the photo is sent (the model never decides who a
 * person is). Searches the programme list by name, file number or legacy code; the search text is never kept.
 */
const props = defineProps<{ modelValue: (PhotoImportOrphanRef & { name: string }) | null; disabled?: boolean }>();
const emit = defineEmits<{ "update:modelValue": [value: (PhotoImportOrphanRef & { name: string }) | null] }>();
const { t } = useI18n();
const orphans = useOrphans();

const query = ref("");
const results = ref<OrphanRow[]>([]);
const searching = ref(false);
const failed = ref(false);
let timer: ReturnType<typeof setTimeout> | null = null;
let controller: AbortController | null = null;

async function search(text: string) {
  controller?.abort();
  controller = new AbortController();
  searching.value = true;
  failed.value = false;
  try {
    const page = await orphans.list({ q: text, page_size: 8 }, { signal: controller.signal });
    results.value = page.items;
  } catch (err) {
    if ((err as { name?: string } | null)?.name === "AbortError") return;
    results.value = [];
    failed.value = true;
  } finally {
    searching.value = false;
  }
}

watch(query, (text) => {
  if (timer) clearTimeout(timer);
  const trimmed = text.trim();
  if (trimmed.length < 2) {
    results.value = [];
    return;
  }
  timer = setTimeout(() => void search(trimmed), 300);
});
onBeforeUnmount(() => {
  if (timer) clearTimeout(timer);
  controller?.abort();
});

function choose(row: OrphanRow) {
  emit("update:modelValue", { id: row.id, file_number: row.file_number, name: row.full_name });
  query.value = "";
  results.value = [];
}
</script>

<template>
  <div class="space-y-v2-8" data-testid="photo-import-orphan-picker">
    <div v-if="props.modelValue" class="flex flex-wrap items-center gap-v2-8 rounded-v2-md border border-v2-border p-v2-8">
      <span class="font-mono text-v2-body-sm text-v2-muted">{{ props.modelValue.file_number }}</span>
      <span class="text-v2-body-sm text-v2-strong" data-testid="photo-import-orphan-chosen">{{ props.modelValue.name }}</span>
      <UiButton size="sm" variant="ghost" class="ms-auto" :disabled="disabled" data-testid="photo-import-orphan-change" @click="emit('update:modelValue', null)">
        {{ t("photoImport.upload.orphanChange") }}
      </UiButton>
    </div>
    <template v-else>
      <div class="relative">
        <Search class="pointer-events-none absolute start-v2-12 top-1/2 size-4 -translate-y-1/2 text-v2-muted" aria-hidden="true" />
        <UiInput v-model="query" class="ps-9" :placeholder="t('photoImport.upload.orphanSearch')" :disabled="disabled" autocomplete="off" data-testid="photo-import-orphan-search" />
      </div>
      <p v-if="searching" class="text-v2-caption text-v2-muted">{{ t("photoImport.upload.orphanSearching") }}</p>
      <p v-else-if="failed" class="text-v2-caption text-v2-problem" role="alert">{{ t("photoImport.upload.orphanFailed") }}</p>
      <p v-else-if="query.trim().length >= 2 && !results.length" class="text-v2-caption text-v2-muted">{{ t("photoImport.upload.orphanNone") }}</p>
      <ul v-if="results.length" class="divide-y divide-v2-border rounded-v2-md border border-v2-border">
        <li v-for="row in results" :key="row.id">
          <button type="button" class="flex w-full items-center gap-v2-8 px-v2-12 py-v2-8 text-start hover:bg-v2-subtle" :data-testid="`photo-import-orphan-${row.id}`" @click="choose(row)">
            <span class="font-mono text-v2-caption text-v2-muted">{{ row.file_number }}</span>
            <span class="text-v2-body-sm text-v2-strong">{{ row.full_name }}</span>
          </button>
        </li>
      </ul>
    </template>
  </div>
</template>
