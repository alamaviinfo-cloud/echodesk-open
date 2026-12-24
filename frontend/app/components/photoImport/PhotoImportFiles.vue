<script setup lang="ts">
import { computed, ref } from "vue";
import { Camera, FileImage, FileText, Images, X } from "lucide-vue-next";
import { isPdf, PHOTO_ACCEPT } from "~/utils/photoImport";

/**
 * The pages of an upload: taken with the phone's camera or picked from the device (photos, scans, PDFs), in order.
 * With `split`, each file says which draft it belongs to (two pages of one form = one draft); a PDF is always one
 * draft of its own on the server. Files stay in this memory until they are sent.
 */
const props = defineProps<{ files: File[]; draftOf: number[]; split: boolean; maxPages: number; maxMb: number; disabled?: boolean }>();
const emit = defineEmits<{ "update:files": [files: File[]]; "update:draftOf": [draftOf: number[]] }>();
const { t } = useI18n();
const fmt = useFormat();
const camera = ref<HTMLInputElement | null>(null);
const picker = ref<HTMLInputElement | null>(null);

function add(event: Event) {
  const input = event.target as HTMLInputElement;
  const picked = Array.from(input.files ?? []);
  input.value = "";
  if (!picked.length) return;
  const next = [...props.files, ...picked];
  const last = props.draftOf.length ? Math.max(...props.draftOf) : 1;
  emit("update:files", next);
  emit("update:draftOf", [...props.draftOf, ...picked.map(() => last)]);
}

function remove(index: number) {
  emit("update:files", props.files.filter((_, i) => i !== index));
  emit("update:draftOf", props.draftOf.filter((_, i) => i !== index));
}

const setDraft = (index: number, value: string) => emit("update:draftOf", props.draftOf.map((draft, i) => (i === index ? Number(value) || 1 : draft)));
const allOne = () => emit("update:draftOf", props.files.map(() => 1));
const eachOwn = () => emit("update:draftOf", props.files.map((_, i) => i + 1));
const draftOptions = computed(() => props.files.map((_, i) => ({ value: String(i + 1), label: t("photoImport.upload.draftN", { n: i + 1 }) })));
const tooMany = computed(() => props.files.length > props.maxPages);
const tooBig = (file: File) => file.size > props.maxMb * 1024 * 1024;
const size = (file: File) => t("photoImport.upload.size", { mb: fmt.number(file.size / (1024 * 1024), 1) });
</script>

<template>
  <div class="space-y-v2-12" data-testid="photo-import-files">
    <div class="flex flex-wrap gap-v2-8">
      <UiButton variant="outline" :disabled="disabled" data-testid="photo-import-camera" @click="camera?.click()">
        <Camera class="size-4" aria-hidden="true" /> {{ t("photoImport.upload.camera") }}
      </UiButton>
      <UiButton variant="outline" :disabled="disabled" data-testid="photo-import-pick" @click="picker?.click()">
        <Images class="size-4" aria-hidden="true" /> {{ t("photoImport.upload.pick") }}
      </UiButton>
      <input ref="camera" type="file" accept="image/*" capture="environment" class="sr-only" tabindex="-1" aria-hidden="true" data-testid="photo-import-camera-input" @change="add" />
      <input ref="picker" type="file" :accept="PHOTO_ACCEPT" multiple class="sr-only" tabindex="-1" aria-hidden="true" data-testid="photo-import-file-input" @change="add" />
    </div>
    <p class="text-v2-caption text-v2-muted">{{ t("photoImport.upload.filesHint", { pages: maxPages, mb: maxMb }) }}</p>

    <template v-if="files.length">
      <div v-if="split && files.length > 1" class="flex flex-wrap items-center gap-v2-8 text-v2-body-sm">
        <span class="text-v2-muted">{{ t("photoImport.upload.splitTitle") }}</span>
        <UiButton size="sm" variant="ghost" :disabled="disabled" data-testid="photo-import-all-one" @click="allOne">{{ t("photoImport.upload.allOne") }}</UiButton>
        <UiButton size="sm" variant="ghost" :disabled="disabled" data-testid="photo-import-each-own" @click="eachOwn">{{ t("photoImport.upload.eachOwn") }}</UiButton>
      </div>
      <ol class="space-y-v2-8">
        <li v-for="(file, index) in files" :key="`${index}-${file.name}-${file.size}`" class="flex flex-wrap items-center gap-v2-8 rounded-v2-md border border-v2-border p-v2-8" :data-testid="`photo-import-file-${index}`">
          <component :is="isPdf(file) ? FileText : FileImage" class="size-4 shrink-0 text-v2-muted" aria-hidden="true" />
          <span class="text-v2-body-sm text-v2-strong">{{ t("photoImport.upload.page", { n: index + 1 }) }}</span>
          <span class="text-v2-caption" :class="tooBig(file) ? 'text-v2-problem' : 'text-v2-muted'">{{ size(file) }}</span>
          <span v-if="split && isPdf(file)" class="text-v2-caption text-v2-muted">{{ t("photoImport.upload.pdfNote") }}</span>
          <UiFormField v-if="split && files.length > 1 && !isPdf(file)" :label="t('photoImport.upload.draftFor', { n: index + 1 })" hide-label class="ms-auto w-36">
            <UiSelect :model-value="String(draftOf[index] ?? 1)" :options="draftOptions" size="sm" :disabled="disabled" @update:model-value="setDraft(index, $event)" />
          </UiFormField>
          <UiIconButton :class="split && files.length > 1 && !isPdf(file) ? '' : 'ms-auto'" size="sm" :label="t('photoImport.upload.removePage', { n: index + 1 })" :disabled="disabled" @click="remove(index)">
            <X class="size-4" aria-hidden="true" />
          </UiIconButton>
        </li>
      </ol>
      <p v-if="tooMany" class="text-v2-body-sm text-v2-problem" role="alert" data-testid="photo-import-too-many">{{ t("photoImport.upload.tooMany", { n: maxPages }) }}</p>
    </template>
  </div>
</template>
