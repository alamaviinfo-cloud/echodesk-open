<script setup lang="ts">
import { ref } from "vue";
import { Upload } from "lucide-vue-next";

/**
 * Multi-file picker: click (or Enter/Space on the focused input) to browse,
 * or drop several files at once. Validation happens in the upload queue so
 * every rejected file is listed with its reason instead of a fleeting toast.
 */
const props = withDefaults(defineProps<{ disabled?: boolean; maxSizeMb?: number }>(), {
  disabled: false,
  maxSizeMb: 25,
});

const emit = defineEmits<{ add: [files: File[]] }>();

const { t } = useI18n();
const dragging = ref(false);
const input = ref<HTMLInputElement | null>(null);

function pick(list: FileList | null | undefined) {
  const files = Array.from(list ?? []);
  if (files.length > 0) emit("add", files);
  // Reset so choosing the same file again (e.g. after removing it) fires change.
  if (input.value) input.value.value = "";
}

function onDrop(event: DragEvent) {
  event.preventDefault();
  dragging.value = false;
  if (!props.disabled) pick(event.dataTransfer?.files);
}

function onDragOver(event: DragEvent) {
  event.preventDefault();
  if (!props.disabled) dragging.value = true;
}
</script>

<template>
  <label
    data-testid="file-dropzone"
    class="flex cursor-pointer flex-col items-center gap-2 rounded-xl border-2 border-dashed px-6 py-7 text-center transition-colors duration-150 focus-within:border-primary-400 focus-within:ring-2 focus-within:ring-primary-200"
    :class="[
      disabled ? 'cursor-not-allowed opacity-50' : '',
      dragging ? 'border-primary-400 bg-primary-50' : 'border-slate-300 bg-slate-50/40 hover:border-slate-400',
    ]"
    @drop="onDrop"
    @dragover="onDragOver"
    @dragleave="dragging = false"
  >
    <input
      ref="input"
      type="file"
      multiple
      class="sr-only"
      data-testid="file-input"
      :disabled="disabled"
      @change="pick(($event.target as HTMLInputElement).files)"
    />
    <Upload class="size-6 text-slate-500" aria-hidden="true" />
    <span class="text-sm font-medium text-slate-700">{{ t("files.selectFiles") }}</span>
    <span class="text-xs text-muted-foreground">{{ t("common.maxFileSize", { n: maxSizeMb }) }}</span>
  </label>
</template>
