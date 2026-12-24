<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { ChevronLeft, ChevronRight, Maximize2 } from "lucide-vue-next";
import type { PhotoImportBox, PhotoImportPage } from "~/types/photoImport";
import { boxStyle } from "~/utils/photoImport";

/**
 * The photographed page beside the fields: the selected field's region framed (the whole page when the model gave
 * no region, a note when it gave no page). Page links are per viewer and expire: a page that no longer loads asks
 * the screen to fetch the draft again (`expired`).
 */
const props = defineProps<{ pages: PhotoImportPage[]; focus: { page: number | null; box: PhotoImportBox | null } | null }>();
const emit = defineEmits<{ expired: [] }>();
const { t } = useI18n();

const current = ref(1);
const page = computed(() => props.pages.find((p) => p.number === current.value) ?? props.pages[0] ?? null);
const count = computed(() => props.pages.length);
const region = computed(() => (props.focus && props.focus.page === page.value?.number ? boxStyle(props.focus.box) : null));
const wholePage = computed(() => !!props.focus && props.focus.page === page.value?.number && !region.value);
const unknownPage = computed(() => !!props.focus && props.focus.page === null);

watch(() => props.focus, (focus) => {
  if (focus?.page && props.pages.some((p) => p.number === focus.page)) current.value = focus.page;
}, { immediate: true });

const step = (by: number) => {
  current.value = Math.min(count.value, Math.max(1, current.value + by));
};
</script>

<template>
  <figure class="space-y-v2-8" data-testid="photo-import-viewer">
    <div v-if="page" class="relative overflow-hidden rounded-v2-md border border-v2-border bg-v2-subtle">
      <img
        :src="page.url"
        :width="page.width || undefined"
        :height="page.height || undefined"
        :alt="t('photoImport.viewer.pageAlt', { n: page.number, total: count })"
        class="block h-auto w-full"
        referrerpolicy="no-referrer"
        data-testid="photo-import-page-image"
        @error="emit('expired')"
      />
      <div
        v-if="region"
        class="pointer-events-none absolute border-2 border-v2-brand"
        :style="region"
        data-testid="photo-import-region"
        aria-hidden="true"
      >
        <div class="absolute inset-0 bg-v2-brand opacity-20" />
      </div>
      <div v-else-if="wholePage" class="pointer-events-none absolute inset-0 border-4 border-dashed border-v2-brand" data-testid="photo-import-whole-page" aria-hidden="true" />
    </div>
    <figcaption class="flex flex-wrap items-center justify-between gap-v2-8 text-v2-caption text-v2-muted">
      <span v-if="unknownPage" data-testid="photo-import-unknown-page">{{ t("photoImport.viewer.unknownPage") }}</span>
      <span v-else-if="wholePage" data-testid="photo-import-whole-note">{{ t("photoImport.viewer.wholePage") }}</span>
      <span v-else-if="!focus">{{ t("photoImport.viewer.pickField") }}</span>
      <span v-else />
      <span class="flex items-center gap-v2-4">
        <template v-if="count > 1">
          <UiIconButton :label="t('photoImport.viewer.previous')" size="sm" variant="ghost" :disabled="current <= 1" data-testid="photo-import-prev" @click="step(-1)">
            <ChevronLeft class="size-4 rtl:-scale-x-100" aria-hidden="true" />
          </UiIconButton>
          <span data-testid="photo-import-page-number">{{ t("photoImport.viewer.pageOf", { n: page?.number ?? 1, total: count }) }}</span>
          <UiIconButton :label="t('photoImport.viewer.next')" size="sm" variant="ghost" :disabled="current >= count" data-testid="photo-import-next" @click="step(1)">
            <ChevronRight class="size-4 rtl:-scale-x-100" aria-hidden="true" />
          </UiIconButton>
        </template>
        <a v-if="page" :href="page.url" target="_blank" rel="noopener noreferrer" class="inline-flex items-center gap-v2-4 text-v2-brand-text hover:underline">
          <Maximize2 class="size-3.5" aria-hidden="true" /> {{ t("photoImport.viewer.open") }}
        </a>
      </span>
    </figcaption>
  </figure>
</template>
