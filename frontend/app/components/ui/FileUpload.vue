<script setup lang="ts">
import { Upload, X } from "lucide-vue-next";
import UploadScanNote from "~/components/uploads/UploadScanNote.vue";
import { useCamUi } from "~/composables/useCamUi";

const props = withDefaults(
  defineProps<{
    modelValue?: File | null;
    accept?: string;
    maxSizeMb?: number;
    disabled?: boolean;
    placeholder?: string;
    /** The picked file is being sent: says the server is also checking it for viruses (the shared upload pipeline). */
    busy?: boolean;
  }>(),
  { accept: "*", maxSizeMb: 10, disabled: false, placeholder: "", busy: false },
);

const emit = defineEmits<{
  "update:modelValue": [value: File | null];
  error: [code: string];
}>();

const { t } = useI18n();
const isDragging = ref(false);
// The drop zone and file chip from `cam-ui.css`.
const cam = useCamUi();
const inputRef = ref<HTMLInputElement | null>(null);

function pickFiles(files: FileList | null) {
  if (!files || files.length === 0) return;
  const file = files[0]!;
  if (file.size > props.maxSizeMb * 1024 * 1024) {
    emit("error", "file_too_large");
    return;
  }
  if (props.accept && props.accept !== "*") {
    const accepted = props.accept.split(",").map((a) => a.trim());
    const matches = accepted.some((a) => {
      if (a.startsWith(".")) return file.name.toLowerCase().endsWith(a.toLowerCase());
      if (a.endsWith("/*")) return file.type.startsWith(a.slice(0, -1));
      return file.type === a;
    });
    if (!matches) {
      emit("error", "invalid_type");
      return;
    }
  }
  emit("update:modelValue", file);
}

function onDrop(e: DragEvent) {
  e.preventDefault();
  isDragging.value = false;
  if (props.disabled) return;
  pickFiles(e.dataTransfer?.files ?? null);
}

function onDragOver(e: DragEvent) {
  e.preventDefault();
  if (!props.disabled) isDragging.value = true;
}

function clear() {
  emit("update:modelValue", null);
  if (inputRef.value) inputRef.value.value = "";
}

function humanSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(2)} MB`;
}
</script>

<template>
  <div>
    <label
      :class="cam
        ? ['block cursor-pointer cam-drop', disabled ? 'opacity-50 cursor-not-allowed' : '', isDragging ? 'cam-drop--over' : '']
        : ['block cursor-pointer rounded-xl border-2 border-dashed transition-colors duration-150 focus-within:border-primary-400 focus-within:ring-2 focus-within:ring-ring',
           disabled ? 'opacity-50 cursor-not-allowed' : '',
           isDragging
             ? 'border-primary-400 bg-primary-50'
             : 'border-slate-300 bg-slate-50/40 hover:border-slate-400']"
      @drop="onDrop"
      @dragover="onDragOver"
      @dragleave="isDragging = false"
    >
      <input
        ref="inputRef"
        type="file"
        class="sr-only"
        :accept="accept"
        :disabled="disabled"
        @change="pickFiles(($event.target as HTMLInputElement).files)"
      />
      <div v-if="modelValue" class="flex items-center gap-3 px-4 py-3">
        <div :class="cam ? 'size-10 grid place-items-center shrink-0 cam-drop-icon' : 'size-10 rounded-lg bg-primary-100 grid place-items-center shrink-0'">
          <Upload :class="cam ? 'size-4' : 'size-4 text-primary-600'" />
        </div>
        <div class="flex-1 min-w-0">
          <p class="text-sm font-medium truncate">{{ modelValue.name }}</p>
          <p class="text-xs text-muted-foreground">{{ humanSize(modelValue.size) }}</p>
        </div>
        <button
          v-if="!disabled"
          type="button"
          class="grid size-9 place-items-center rounded-lg text-muted-foreground hover:bg-rose-50 hover:text-rose-600"
          :aria-label="t('common.remove')"
          @click.prevent="clear"
        >
          <X class="size-4" />
        </button>
      </div>
      <div v-else class="flex flex-col items-center gap-2 px-6 py-8 text-center">
        <span v-if="cam" class="cam-drop-icon cam-drop-lift grid size-10 place-items-center" aria-hidden="true"><Upload class="size-5" /></span>
        <Upload v-else class="size-6 text-muted-foreground" />
        <p class="text-sm text-muted-foreground">{{ placeholder || t("common.chooseFile") }}</p>
        <p class="text-xs text-muted-foreground">{{ t("common.maxFileSize", { n: maxSizeMb }) }}</p>
      </div>
    </label>
    <UploadScanNote :active="busy" class="mt-1.5" />
  </div>
</template>
