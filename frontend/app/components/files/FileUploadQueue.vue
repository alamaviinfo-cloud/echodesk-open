<script setup lang="ts">
import { computed } from "vue";
import { AlertCircle, CheckCircle2, Clock, RotateCw, X } from "lucide-vue-next";
import type { UploadQueueItem } from "~/types";
import FileSize from "./FileSize.vue";

const props = defineProps<{
  items: UploadQueueItem[];
  /** While a batch runs names are frozen so the request matches what's shown. */
  locked: boolean;
}>();

const emit = defineEmits<{
  rename: [key: number, name: string];
  retry: [key: number];
  remove: [key: number];
}>();

const { t } = useI18n();

const doneCount = computed(() => props.items.filter((item) => item.status === "done").length);
const scanning = computed(() => props.items.some((item) => item.status === "scanning"));

function canEditName(item: UploadQueueItem): boolean {
  return !props.locked && (item.status === "queued" || (item.status === "failed" && item.retryable));
}
</script>

<template>
  <div data-testid="upload-queue">
    <p class="mb-2 text-xs font-medium text-slate-600" aria-live="polite" data-testid="upload-progress">
      {{ t("files.uploadProgress", { done: doneCount, total: items.length }) }}<template v-if="scanning"> · {{ t("files.uploadStatus.scanning") }}</template>
    </p>
    <ul class="divide-y divide-border overflow-hidden rounded-xl border border-border">
      <li
        v-for="item in items"
        :key="item.key"
        data-testid="upload-item"
        :data-status="item.status"
        class="flex items-start gap-3 px-3 py-2.5"
        :class="item.status === 'failed' ? 'bg-red-50/60' : ''"
      >
        <div class="mt-2 shrink-0" aria-hidden="true">
          <UiSpinner v-if="item.status === 'uploading' || item.status === 'scanning'" class="size-4 text-primary-600" />
          <CheckCircle2 v-else-if="item.status === 'done'" class="size-4 text-emerald-600" />
          <AlertCircle v-else-if="item.status === 'failed'" class="size-4 text-red-600" />
          <Clock v-else class="size-4 text-slate-500" />
        </div>

        <div class="min-w-0 flex-1">
          <UiInput
            v-if="canEditName(item)"
            :model-value="item.name"
            class="h-9"
            :aria-label="`${t('files.name')} – ${item.file.name}`"
            data-testid="upload-item-name"
            @update:model-value="emit('rename', item.key, $event)"
          />
          <p v-else class="truncate py-1.5 text-sm font-medium text-foreground">{{ item.name }}</p>
          <p class="mt-0.5 flex flex-wrap gap-x-2 text-xs text-muted-foreground">
            <FileSize :bytes="item.file.size" />
            <span :class="item.status === 'failed' ? 'font-medium text-red-700' : ''">
              {{ t(`files.uploadStatus.${item.status}`) }}
            </span>
          </p>
          <div
            v-if="item.status === 'uploading'"
            role="progressbar"
            :aria-valuenow="Math.round((item.progress ?? 0) * 100)"
            aria-valuemin="0"
            aria-valuemax="100"
            :aria-label="`${t('files.uploadStatus.uploading')} – ${item.name}`"
            class="mt-1.5 h-1.5 overflow-hidden rounded-full bg-slate-100"
          >
            <div class="h-full rounded-full bg-primary-500 transition-[width] duration-200" :style="{ width: `${Math.round((item.progress ?? 0) * 100)}%` }" />
          </div>
          <p v-if="item.status === 'failed' && item.error" class="mt-0.5 text-xs text-red-700" data-testid="upload-item-error">
            {{ item.error }}
          </p>
        </div>

        <div class="flex shrink-0 items-center gap-0.5">
          <UiIconButton
            v-if="item.status === 'failed' && item.retryable && !locked"
            size="sm"
            :label="`${t('common.retry')} – ${item.name}`"
            data-testid="upload-item-retry"
            @click="emit('retry', item.key)"
          >
            <RotateCw class="size-4" />
          </UiIconButton>
          <UiIconButton
            v-if="!locked && (item.status === 'queued' || item.status === 'failed')"
            size="sm"
            variant="danger"
            :label="t('common.removeItem', { name: item.name })"
            data-testid="upload-item-remove"
            @click="emit('remove', item.key)"
          >
            <X class="size-4" />
          </UiIconButton>
        </div>
      </li>
    </ul>
  </div>
</template>
