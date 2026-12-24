<script setup lang="ts">
import { Camera, FileText, Paperclip, X } from "lucide-vue-next";

// Documents for an application: "Take a photo" opens the phone camera, "Choose a file" the files.
// The chosen files are listed with their size and can be removed before sending.
const props = defineProps<{ modelValue: File[]; disabled?: boolean }>();
const emit = defineEmits<{ "update:modelValue": [files: File[]] }>();

const { t } = useI18n();
const fmt = useFormat();
const camera = ref<HTMLInputElement | null>(null);
const picker = ref<HTMLInputElement | null>(null);

function add(event: Event) {
  const input = event.target as HTMLInputElement;
  const picked = Array.from(input.files ?? []);
  if (picked.length) emit("update:modelValue", [...props.modelValue, ...picked]);
  input.value = "";
}

function remove(index: number) {
  emit("update:modelValue", props.modelValue.filter((_, i) => i !== index));
}

function size(bytes: number): string {
  return bytes >= 1024 * 1024 ? `${fmt.number(Math.round(bytes / 104857.6) / 10)} MB` : `${fmt.number(Math.max(1, Math.round(bytes / 1024)))} KB`;
}
</script>

<template>
  <div class="space-y-2">
    <div class="grid grid-cols-2 gap-2">
      <UiButton type="button" variant="outline" class="h-12" :disabled="disabled" data-testid="apply-camera" @click="camera?.click()">
        <Camera class="size-5" aria-hidden="true" /> {{ t("apply.takePhoto") }}
      </UiButton>
      <UiButton type="button" variant="outline" class="h-12" :disabled="disabled" data-testid="apply-pick-file" @click="picker?.click()">
        <Paperclip class="size-5" aria-hidden="true" /> {{ t("apply.chooseFile") }}
      </UiButton>
    </div>
    <input ref="camera" type="file" accept="image/*" capture="environment" class="sr-only" tabindex="-1" :aria-label="t('apply.takePhoto')" @change="add" />
    <input
      ref="picker"
      type="file"
      accept="image/*,application/pdf"
      multiple
      class="sr-only"
      tabindex="-1"
      :aria-label="t('apply.chooseFile')"
      @change="add"
    />
    <ul v-if="modelValue.length" class="space-y-1.5" data-testid="apply-files">
      <li v-for="(file, index) in modelValue" :key="`${file.name}-${index}`" class="flex items-center gap-2 rounded-lg bg-slate-50 px-3 py-2 text-sm">
        <FileText class="size-4 shrink-0 text-slate-500" aria-hidden="true" />
        <span class="min-w-0 flex-1 truncate text-slate-700">{{ file.name }}</span>
        <span class="shrink-0 tabular-nums text-slate-500">{{ size(file.size) }}</span>
        <UiIconButton size="sm" variant="ghost" :label="t('apply.removeFile', { name: file.name })" :disabled="disabled" @click="remove(index)">
          <X class="size-4" />
        </UiIconButton>
      </li>
    </ul>
    <p v-else class="text-sm text-slate-500">{{ t("apply.fileHint") }}</p>
  </div>
</template>
