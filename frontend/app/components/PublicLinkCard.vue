<script setup lang="ts">
import QRCode from "qrcode";
import { Check, Copy, Download, ExternalLink } from "lucide-vue-next";

const props = defineProps<{
  /** Absolute public URL to share. */
  url: string;
  title?: string;
  description?: string;
  /** File name (without extension) for the downloaded QR image. */
  downloadName?: string;
}>();

const { t } = useI18n();
const toast = useToast();
const qr = ref("");
const copied = ref(false);
const input = ref<HTMLInputElement | null>(null);

watch(
  () => props.url,
  async (url) => {
    qr.value = url ? await QRCode.toDataURL(url, { margin: 1, width: 512 }) : "";
  },
  { immediate: true },
);

async function copy() {
  try {
    await navigator.clipboard.writeText(props.url);
    copied.value = true;
    setTimeout(() => (copied.value = false), 2000);
  } catch {
    // Clipboard blocked: select the text so the user can copy it manually.
    input.value?.select();
    toast.info(t("publicLink.copyManually"));
  }
}
</script>

<template>
  <div class="flex flex-col gap-4 rounded-2xl border border-border bg-card p-4 sm:flex-row sm:items-center" data-testid="public-link-card">
    <img v-if="qr" :src="qr" :alt="t('publicLink.qrAlt')" class="size-28 shrink-0 rounded-lg border border-border bg-logo-surface p-1" />
    <div class="min-w-0 flex-1 space-y-2">
      <div>
        <p class="font-medium">{{ title || t("publicLink.title") }}</p>
        <p v-if="description" class="text-sm text-muted-foreground">{{ description }}</p>
      </div>
      <div class="flex gap-2">
        <input
          ref="input"
          :value="url"
          readonly
          :aria-label="t('publicLink.url')"
          class="h-9 min-w-0 flex-1 rounded-lg border border-input bg-muted/40 px-3 font-mono text-xs text-slate-700"
          @focus="($event.target as HTMLInputElement).select()"
        />
        <UiButton size="sm" variant="outline" data-testid="public-link-copy" @click="copy">
          <Check v-if="copied" class="size-4 text-emerald-600" />
          <Copy v-else class="size-4" />
          {{ copied ? t("publicLink.copied") : t("publicLink.copy") }}
        </UiButton>
      </div>
      <div class="flex flex-wrap gap-2">
        <a
          v-if="qr"
          :href="qr"
          :download="`${downloadName || 'qr'}.png`"
          class="inline-flex h-9 items-center gap-2 rounded-lg border border-input bg-background px-3 text-sm font-medium shadow-sm hover:bg-muted"
        >
          <Download class="size-4" /> {{ t("publicLink.downloadQr") }}
        </a>
        <a
          :href="url"
          target="_blank"
          rel="noopener"
          class="inline-flex h-9 items-center gap-2 rounded-lg px-3 text-sm font-medium text-primary-700 hover:bg-primary-50"
        >
          <ExternalLink class="size-4" /> {{ t("publicLink.open") }}
        </a>
      </div>
    </div>
  </div>
</template>
