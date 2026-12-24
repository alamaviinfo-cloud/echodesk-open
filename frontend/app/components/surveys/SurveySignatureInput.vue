<script setup lang="ts">
import { computed, onBeforeUnmount, ref, useId, watch } from "vue";
import { Check, ChevronLeft, PenLine, X } from "lucide-vue-next";
import type { SurveyMediaValue } from "~/types/surveys";
import BeneficiarySignaturePad from "~/components/beneficiaries/BeneficiarySignaturePad.vue";
import { useSurveyChrome } from "~/composables/useSurveyChrome";
import { isMediaValue } from "~/utils/surveys/answers";
import { newUuid } from "~/utils/surveys/sync";

/** A signature answer: "Sign" opens the whole screen as the signing box (as in the distribution flow). */
const props = defineProps<{ modelValue: unknown; title: string }>();
const emit = defineEmits<{ "update:modelValue": [value: SurveyMediaValue | null] }>();
const st = useSurveyChrome();
const titleId = useId();
const open = ref(false);
const error = ref("");
const panel = ref<HTMLElement | null>(null);
const pad = ref<InstanceType<typeof BeneficiarySignaturePad> | null>(null);
const previewUrl = ref("");
const value = computed(() => (isMediaValue(props.modelValue) ? props.modelValue : null));

useOverlay({ open: () => open.value, panel, onEscape: () => (open.value = false) });

async function save() {
  const blob = (await pad.value?.getSignature()) ?? null;
  if (!blob) return void (error.value = st("surveys.renderer.signatureEmpty"));
  emit("update:modelValue", { kind: "media", client_media_id: newUuid(), media_id: null, name: "signature.png", blob });
  open.value = false;
}

watch(value, (media) => {
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value);
  previewUrl.value = media && typeof URL.createObjectURL === "function" ? URL.createObjectURL(media.blob) : "";
}, { immediate: true });
onBeforeUnmount(() => previewUrl.value && URL.revokeObjectURL(previewUrl.value));
</script>

<template>
  <div>
    <div v-if="value" class="flex items-center gap-3 rounded-xl border border-border bg-card p-2.5" data-testid="survey-signature-preview">
      <img v-if="previewUrl" :src="previewUrl" alt="" class="h-16 w-32 shrink-0 rounded-lg bg-logo-surface object-contain">
      <span class="min-w-0 flex-1 text-sm">{{ st("surveys.renderer.signatureTaken") }}</span>
      <UiIconButton :label="st('surveys.renderer.signatureRemove')" @click="emit('update:modelValue', null)"><X class="size-5" /></UiIconButton>
    </div>
    <UiButton v-else type="button" variant="outline" class="h-12 w-full text-base" data-testid="survey-signature-open" @click="open = true; error = ''">
      <PenLine class="size-5" aria-hidden="true" /> {{ st("surveys.renderer.signatureTake") }}
    </UiButton>

    <Teleport to="body">
      <div v-if="open" class="fixed inset-0 z-[70] flex bg-background">
        <div ref="panel" role="dialog" aria-modal="true" :aria-labelledby="titleId" class="flex h-full w-full flex-col pb-safe pl-safe pr-safe pt-safe" data-no-ptr>
          <header class="flex items-center gap-2 border-b border-border px-2 py-2">
            <UiButton variant="ghost" class="min-h-11" @click="open = false">
              <ChevronLeft class="size-5 rtl:-scale-x-100" aria-hidden="true" /> {{ st("surveys.renderer.back") }}
            </UiButton>
            <h2 :id="titleId" class="min-w-0 flex-1 truncate text-base font-semibold">{{ title }}</h2>
          </header>
          <div class="flex min-h-0 flex-1 flex-col p-3">
            <BeneficiarySignaturePad ref="pad" fill class="min-h-0 flex-1" :error="error" @change="error = ''" />
          </div>
          <footer class="flex justify-end border-t border-border px-3 py-2">
            <UiButton class="h-12 min-w-[8.5rem] text-base" data-testid="survey-signature-save" @click="save">
              <Check class="size-5" aria-hidden="true" /> {{ st("surveys.renderer.signatureSave") }}
            </UiButton>
          </footer>
        </div>
      </div>
    </Teleport>
  </div>
</template>
