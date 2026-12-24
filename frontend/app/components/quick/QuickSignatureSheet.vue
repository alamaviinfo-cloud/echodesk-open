<script setup lang="ts">
import { ref, useId } from "vue";
import { AlertTriangle, Check, ChevronLeft } from "lucide-vue-next";
import BeneficiarySignaturePad from "~/components/beneficiaries/BeneficiarySignaturePad.vue";

/**
 * Full-screen signing for the distribution flow: the whole phone (portrait or
 * landscape) is the signature box, with "ID seen" and save at the bottom.
 */
const props = defineProps<{
  open: boolean;
  personName: string;
  /** "2 × Food parcel" */
  summary: string;
  saving: boolean;
  error: string;
  /** The distribution was saved, only the signature upload failed: a retry sends just the signature. */
  retryOnly: boolean;
}>();

const idVerified = defineModel<boolean>("idVerified", { required: true });
/** blob: the drawn/uploaded signature (null when skipped on purpose). */
const emit = defineEmits<{ back: []; save: [blob: Blob | null, allowUnsigned: boolean]; change: [] }>();

const { t } = useI18n();
const titleId = useId();
const panel = ref<HTMLElement | null>(null);
const pad = ref<InstanceType<typeof BeneficiarySignaturePad> | null>(null);

useOverlay({ open: () => props.open, panel, onEscape: () => emit("back") });

async function submit(allowUnsigned: boolean) {
  const blob = allowUnsigned ? null : ((await pad.value?.getSignature()) ?? null);
  emit("save", blob, allowUnsigned);
}
</script>

<template>
  <Teleport to="body">
    <!-- Phones (any orientation): the whole screen. Mouse + wide screen: a centered panel. -->
    <div v-if="open" class="fixed inset-0 z-[70] flex bg-slate-900/40 [@media(pointer:fine)_and_(min-width:640px)]:items-center [@media(pointer:fine)_and_(min-width:640px)]:justify-center [@media(pointer:fine)_and_(min-width:640px)]:p-6">
      <div
        ref="panel"
        role="dialog"
        aria-modal="true"
        :aria-labelledby="titleId"
        class="flex h-full w-full flex-col bg-background pb-safe pl-safe pr-safe pt-safe [@media(pointer:fine)_and_(min-width:640px)]:h-[min(40rem,100%)] [@media(pointer:fine)_and_(min-width:640px)]:max-w-2xl [@media(pointer:fine)_and_(min-width:640px)]:overflow-hidden [@media(pointer:fine)_and_(min-width:640px)]:rounded-2xl [@media(pointer:fine)_and_(min-width:640px)]:shadow-xl"
        data-testid="quick-signature"
      >
        <header class="flex items-center gap-2 border-b border-border px-2 py-2">
          <button
            type="button"
            class="inline-flex min-h-11 items-center gap-1 rounded-lg px-2 text-sm font-medium text-slate-600 active:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            data-testid="quick-signature-back"
            @click="emit('back')"
          >
            <ChevronLeft class="size-5" aria-hidden="true" /> {{ t("quick.back") }}
          </button>
          <div class="min-w-0 flex-1">
            <h2 :id="titleId" class="text-base font-semibold leading-tight">{{ t("quick.sign.title") }}</h2>
            <p class="truncate text-sm text-slate-600">{{ personName }} · {{ summary }}</p>
          </div>
        </header>

        <!-- A phone on its side (short screen): the controls move into a column beside the signature. -->
        <div class="flex min-h-0 flex-1 flex-col [@media(max-height:500px)]:flex-row">
        <div class="flex min-h-0 flex-1 flex-col gap-2 p-3">
          <p
            v-if="retryOnly"
            class="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900"
            role="status"
            data-testid="quick-signature-retry"
          >
            <AlertTriangle class="mt-0.5 size-4 shrink-0" aria-hidden="true" /> {{ t("beneficiaries.signatureRetryNotice") }}
          </p>
          <BeneficiarySignaturePad ref="pad" fill class="min-h-0 flex-1" :error="error" @change="emit('change')" />
        </div>

        <footer class="flex flex-wrap items-center gap-2 border-t border-border px-3 py-2 [@media(max-height:500px)]:w-56 [@media(max-height:500px)]:flex-col [@media(max-height:500px)]:items-stretch [@media(max-height:500px)]:justify-end [@media(max-height:500px)]:border-l [@media(max-height:500px)]:border-t-0">
          <label class="inline-flex min-h-11 cursor-pointer items-center gap-2.5 text-sm font-medium" :class="retryOnly ? 'opacity-50' : ''">
            <input v-model="idVerified" type="checkbox" class="size-5 accent-primary-600" :disabled="retryOnly" data-testid="quick-id-verified">
            {{ t("quick.sign.idVerified") }}
          </label>
          <div class="ml-auto flex items-center gap-2 [@media(max-height:500px)]:ml-0 [@media(max-height:500px)]:flex-col [@media(max-height:500px)]:items-stretch">
            <UiButton
              v-if="error && !retryOnly"
              variant="ghost"
              class="h-12"
              :disabled="saving"
              data-testid="quick-save-unsigned"
              @click="submit(true)"
            >
              {{ t("beneficiaries.saveWithoutSignature") }}
            </UiButton>
            <UiButton class="h-12 min-w-[8.5rem] text-base" :loading="saving" data-testid="quick-save-distribution" @click="submit(false)">
              <Check v-if="!saving" class="size-5" aria-hidden="true" />
              {{ retryOnly ? t("beneficiaries.retrySignatureUpload") : t("quick.sign.save") }}
            </UiButton>
          </div>
        </footer>
        </div>
      </div>
    </div>
  </Teleport>
</template>
