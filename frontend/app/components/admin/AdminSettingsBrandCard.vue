<script setup lang="ts">
import { ImagePlus, Trash2 } from "lucide-vue-next";
import type { Charity } from "~/types";
import UploadScanNote from "~/components/uploads/UploadScanNote.vue";

/**
 * Settings → Organization details › Logo and colour: the logo uploads / is removed at once; the brand colour is a field of
 * the surrounding form (`v-model:color`) and is saved with its one Save (the theme follows once it is saved).
 */
const props = defineProps<{ readonly: boolean }>();
const color = defineModel<string>("color", { required: true });

const MAX_LOGO_BYTES = 2 * 1024 * 1024;
const LOGO_TYPES = "image/png,image/jpeg,image/webp";

const { t } = useI18n();
const api = useApi();
const charity = useCharity();
const toast = useToast();
const dialog = useConfirm();

const uploading = ref(false);
const fileInput = ref<HTMLInputElement | null>(null);

const logo = computed(() => charity.current.value?.logo || "");

function updateCurrent(updated: Charity) {
  const current = charity.current.value;
  if (current) charity.setCurrent({ ...current, ...updated });
}

async function upload(file: File) {
  const current = charity.current.value;
  if (!current || props.readonly) return;
  if (file.size > MAX_LOGO_BYTES) {
    toast.error(t("settings.brand.tooLarge"));
    return;
  }
  const body = new FormData();
  body.append("file", file);
  uploading.value = true;
  try {
    updateCurrent(await api.upload<Charity>(`/charities/${current.id}/logo`, body));
    toast.success(t("settings.brand.uploaded"));
  } catch (err) {
    toast.error(api.resolveError(err));
  } finally {
    uploading.value = false;
    if (fileInput.value) fileInput.value.value = "";
  }
}

function onFile(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0];
  if (file) void upload(file);
}

async function removeLogo() {
  const current = charity.current.value;
  if (!current || props.readonly) return;
  if (!(await dialog.confirm({ message: t("settings.brand.removeConfirm"), danger: true, confirmText: t("settings.brand.remove") }))) return;
  try {
    updateCurrent(await api.delete<Charity>(`/charities/${current.id}/logo`));
    toast.success(t("settings.brand.removed"));
  } catch (err) {
    toast.error(api.resolveError(err));
  }
}
</script>

<template>
  <div class="space-y-v2-24" data-testid="settings-brand">
    <div>
      <h4 class="text-sm font-medium text-foreground">{{ t("settings.brand.logo") }}</h4>
      <div class="mt-2 flex flex-wrap items-center gap-4">
        <div class="grid size-20 shrink-0 place-items-center overflow-hidden rounded-xl border border-border bg-white">
          <img v-if="logo" :src="logo" alt="" class="bg-logo-surface size-full object-contain p-1.5" data-testid="settings-logo-preview" />
          <span v-else class="px-2 text-center text-xs text-slate-500">{{ t("settings.brand.noLogo") }}</span>
        </div>
        <div v-if="!readonly" class="flex flex-wrap gap-2">
          <input ref="fileInput" type="file" :accept="LOGO_TYPES" class="sr-only" data-testid="settings-logo-input" @change="onFile" />
          <UiButton variant="outline" :loading="uploading" data-testid="settings-logo-upload" @click="fileInput?.click()">
            <ImagePlus class="size-4" aria-hidden="true" /> {{ logo ? t("settings.brand.replace") : t("settings.brand.upload") }}
          </UiButton>
          <UiButton v-if="logo" variant="ghost" data-testid="settings-logo-remove" @click="removeLogo">
            <Trash2 class="size-4" aria-hidden="true" /> {{ t("settings.brand.remove") }}
          </UiButton>
        </div>
      </div>
      <UploadScanNote v-if="!readonly" :active="uploading" class="mt-2" />
      <p class="mt-2 text-xs text-slate-600">{{ t("settings.brand.logoHint") }}</p>
    </div>

    <div>
      <h4 class="text-sm font-medium text-foreground">{{ t("settings.brand.color") }}</h4>
      <p class="mb-3 mt-0.5 text-xs text-slate-600">{{ t("settings.brand.colorHint") }}</p>
      <AdminSettingsColorPicker v-model="color" :disabled="readonly" />
    </div>
  </div>
</template>
