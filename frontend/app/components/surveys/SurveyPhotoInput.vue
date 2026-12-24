<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { Camera, ImagePlus, X } from "lucide-vue-next";
import type { SurveyMediaValue } from "~/types/surveys";
import { useSurveyChrome } from "~/composables/useSurveyChrome";
import { isMediaValue } from "~/utils/surveys/answers";
import { newUuid } from "~/utils/surveys/sync";
import { shrinkPhoto } from "~/utils/imageResize";

/** A photo answer: rear camera on phones or a picked image, shrunk on the device before it is queued. */
const props = defineProps<{ modelValue: unknown }>();
const emit = defineEmits<{ "update:modelValue": [value: SurveyMediaValue | null] }>();
const st = useSurveyChrome();
const MAX_BYTES = 10 * 1024 * 1024;
const preparing = ref(false);
const tooLarge = ref(false);
const previewUrl = ref("");
const value = computed(() => (isMediaValue(props.modelValue) ? props.modelValue : null));

async function onPick(event: Event) {
  const input = event.target as HTMLInputElement;
  const picked = input.files?.[0];
  input.value = "";
  if (!picked) return;
  preparing.value = true;
  const file = await shrinkPhoto(picked);
  preparing.value = false;
  tooLarge.value = file.size > MAX_BYTES;
  if (tooLarge.value) return;
  emit("update:modelValue", { kind: "media", client_media_id: newUuid(), media_id: null, name: file.name || "photo.jpg", blob: file });
}

watch(value, (media) => {
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value);
  previewUrl.value = media && typeof URL.createObjectURL === "function" ? URL.createObjectURL(media.blob) : "";
}, { immediate: true });
onBeforeUnmount(() => previewUrl.value && URL.revokeObjectURL(previewUrl.value));
</script>

<template>
  <div class="space-y-2">
    <div v-if="value" class="flex items-center gap-3 rounded-xl border border-border bg-card p-2.5" data-testid="survey-photo-preview">
      <img v-if="previewUrl" :src="previewUrl" alt="" class="size-20 shrink-0 rounded-lg bg-logo-surface object-cover">
      <p class="min-w-0 flex-1 truncate text-sm">{{ value.name }}</p>
      <UiIconButton :label="st('surveys.renderer.photoRemove')" @click="emit('update:modelValue', null)"><X class="size-5" /></UiIconButton>
    </div>
    <div v-else class="grid gap-2" :aria-busy="preparing || undefined">
      <label class="flex min-h-12 cursor-pointer items-center justify-center gap-2 rounded-xl bg-primary px-4 text-base font-medium text-primary-foreground focus-within:ring-2 focus-within:ring-ring [@media(pointer:fine)]:hidden">
        <Camera class="size-5" aria-hidden="true" /> {{ preparing ? st("surveys.renderer.photoPreparing") : st("surveys.renderer.photoTake") }}
        <input type="file" accept="image/*" capture="environment" class="sr-only" data-testid="survey-photo-camera" @change="onPick">
      </label>
      <label class="flex min-h-12 cursor-pointer items-center justify-center gap-2 rounded-xl border border-input bg-background px-4 text-base font-medium focus-within:ring-2 focus-within:ring-ring">
        <ImagePlus class="size-5 text-muted-foreground" aria-hidden="true" /> {{ st("surveys.renderer.photoPick") }}
        <input type="file" accept="image/jpeg,image/png,image/webp,image/heic,.heic" class="sr-only" data-testid="survey-photo-file" @change="onPick">
      </label>
    </div>
    <p v-if="tooLarge" class="text-sm text-danger" role="alert">{{ st("surveys.renderer.photoTooLarge") }}</p>
  </div>
</template>
