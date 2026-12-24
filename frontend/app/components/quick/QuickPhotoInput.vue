<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { Camera, FileText, Paperclip, X } from "lucide-vue-next";
import { shrinkPhoto } from "~/utils/imageResize";

/**
 * "Take a photo" (opens the rear camera on phones) + "Choose a file" (gallery, PDF),
 * then a preview with "Remove". Large camera photos are shrunk before upload.
 */
const props = withDefaults(defineProps<{
  cameraLabel: string;
  fileLabel: string;
  /** Accept list of the "Choose a file" picker. */
  accept?: string;
  maxSizeMb?: number;
  /** Smaller preview row (the confirm step, where the form matters more). */
  compact?: boolean;
}>(), { accept: "image/*,application/pdf,.pdf", maxSizeMb: 10 });

const model = defineModel<File | null>({ required: true });
const emit = defineEmits<{ "too-large": [] }>();
const { t } = useI18n();
const fmt = useFormat();
const preparing = ref(false);
const previewUrl = ref("");

const isImage = computed(() => !!model.value?.type.startsWith("image/"));

async function onPick(event: Event) {
  const input = event.target as HTMLInputElement;
  const picked = input.files?.[0];
  input.value = ""; // picking the same photo again must fire change
  if (!picked) return;
  preparing.value = true;
  const file = await shrinkPhoto(picked);
  preparing.value = false;
  if (file.size > props.maxSizeMb * 1024 * 1024) return emit("too-large");
  model.value = file;
}

watch(model, (file) => {
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value);
  previewUrl.value = file && file.type.startsWith("image/") && typeof URL.createObjectURL === "function" ? URL.createObjectURL(file) : "";
}, { immediate: true });
onBeforeUnmount(() => {
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value);
});
</script>

<template>
  <div>
    <div v-if="model" class="flex items-center gap-3 rounded-2xl border border-border bg-card" :class="compact ? 'p-2' : 'p-3'" data-testid="quick-photo-preview">
      <img v-if="isImage && previewUrl" :src="previewUrl" alt="" class="shrink-0 rounded-lg object-cover" :class="compact ? 'size-12' : 'size-20'">
      <span v-else class="grid shrink-0 place-items-center rounded-lg bg-muted text-slate-500" :class="compact ? 'size-12' : 'size-20'" aria-hidden="true">
        <FileText :class="compact ? 'size-6' : 'size-8'" />
      </span>
      <div class="min-w-0 flex-1">
        <p class="truncate text-sm font-medium">{{ model.name }}</p>
        <p class="text-xs text-slate-500">{{ fmt.number(model.size / 1024, 0) }} KB</p>
      </div>
      <UiIconButton :label="t('quick.photo.remove')" data-testid="quick-photo-remove" @click="model = null">
        <X class="size-5" />
      </UiIconButton>
    </div>

    <div v-else class="grid gap-2" :aria-busy="preparing || undefined">
      <!-- Mouse-driven computers have no rear camera to open: they get the file picker only. -->
      <label
        class="flex min-h-14 cursor-pointer items-center justify-center gap-2 rounded-xl bg-primary px-4 [@media(pointer:fine)]:hidden text-base font-medium text-primary-foreground shadow-sm transition-transform duration-150 active:scale-[0.98] focus-within:ring-2 focus-within:ring-ring focus-within:ring-offset-2"
      >
        <Camera class="size-5" aria-hidden="true" /> {{ preparing ? t("quick.photo.preparing") : cameraLabel }}
        <input type="file" accept="image/*" capture="environment" class="sr-only" data-testid="quick-photo-camera" @change="onPick">
      </label>
      <label
        class="flex min-h-12 cursor-pointer items-center justify-center gap-2 rounded-xl border border-input bg-background px-4 text-base font-medium shadow-sm transition-transform duration-150 active:scale-[0.98] focus-within:ring-2 focus-within:ring-ring focus-within:ring-offset-2"
      >
        <Paperclip class="size-5 text-slate-500" aria-hidden="true" /> {{ fileLabel }}
        <input type="file" :accept="accept" class="sr-only" data-testid="quick-photo-file" @change="onPick">
      </label>
    </div>
  </div>
</template>
