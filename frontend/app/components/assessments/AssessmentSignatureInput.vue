<script setup lang="ts">
import { ref, useId } from "vue";
import { Check, ChevronLeft, PenLine, X } from "lucide-vue-next";
import BeneficiarySignaturePad from "~/components/beneficiaries/BeneficiarySignaturePad.vue";

/**
 * The optional consent signature: "Sign" opens the whole screen as the signing box (the distribution and survey
 * pad). Kept as a PNG data URL in the form (and, unsent, in the device queue); the server re-encodes and stores it
 * privately (`consent_signature_data`).
 */
defineProps<{ modelValue: string | null }>();
const emit = defineEmits<{ "update:modelValue": [value: string | null] }>();
const { t } = useI18n();
const titleId = useId();
const open = ref(false);
const error = ref("");
const panel = ref<HTMLElement | null>(null);
const pad = ref<InstanceType<typeof BeneficiarySignaturePad> | null>(null);

useOverlay({ open: () => open.value, panel, onEscape: () => (open.value = false) });

const asDataUrl = (blob: Blob) =>
  new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });

async function save() {
  const blob = (await pad.value?.getSignature()) ?? null;
  if (!blob) return void (error.value = t("assessments.collect.signatureEmpty"));
  emit("update:modelValue", await asDataUrl(blob));
  open.value = false;
}
</script>

<template>
  <div>
    <div v-if="modelValue" class="flex items-center gap-v2-12 rounded-v2-md border border-v2-border bg-v2-surface p-v2-8" data-testid="assessment-signature-preview">
      <img :src="modelValue" alt="" class="h-16 w-32 shrink-0 rounded-v2-sm bg-logo-surface object-contain">
      <span class="min-w-0 flex-1 text-sm">{{ t("assessments.collect.signatureTaken") }}</span>
      <UiIconButton :label="t('assessments.collect.signatureRemove')" @click="emit('update:modelValue', null)"><X class="size-5" /></UiIconButton>
    </div>
    <UiButton v-else type="button" variant="outline" class="h-12 w-full text-base" data-testid="assessment-signature-open" @click="open = true; error = ''">
      <PenLine class="size-5" aria-hidden="true" /> {{ t("assessments.collect.signatureTake") }}
    </UiButton>
    <Teleport to="body">
      <div v-if="open" class="fixed inset-0 z-[70] flex bg-background">
        <div ref="panel" role="dialog" aria-modal="true" :aria-labelledby="titleId" class="flex h-full w-full flex-col pb-safe pl-safe pr-safe pt-safe" data-no-ptr>
          <header class="flex items-center gap-v2-8 border-b border-v2-border px-v2-8 py-v2-8">
            <UiButton variant="ghost" class="min-h-11" @click="open = false">
              <ChevronLeft class="size-5 rtl:-scale-x-100" aria-hidden="true" /> {{ t("assessments.collect.back") }}
            </UiButton>
            <h2 :id="titleId" class="min-w-0 flex-1 truncate text-base font-semibold">{{ t("assessments.collect.signatureTitle") }}</h2>
          </header>
          <div class="flex min-h-0 flex-1 flex-col p-v2-12">
            <BeneficiarySignaturePad ref="pad" fill class="min-h-0 flex-1" :error="error" @change="error = ''" />
          </div>
          <footer class="flex justify-end border-t border-v2-border px-v2-12 py-v2-8">
            <UiButton class="h-12 min-w-[8.5rem] text-base" data-testid="assessment-signature-save" @click="save">
              <Check class="size-5" aria-hidden="true" /> {{ t("assessments.collect.signatureSave") }}
            </UiButton>
          </footer>
        </div>
      </div>
    </Teleport>
  </div>
</template>
