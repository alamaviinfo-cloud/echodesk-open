<script setup lang="ts">
import { Check } from "lucide-vue-next";
import type { Distribution } from "~/types";
import BeneficiarySignaturePad from "~/components/beneficiaries/BeneficiarySignaturePad.vue";

/** Captures or replaces the recipient's signature of one distribution (today's `POST …/distributions/{id}/signature`). */
const props = defineProps<{ charityId: string; target: Distribution | null; recipient: string }>();
const emit = defineEmits<{ close: []; saved: [] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();

const saving = ref(false);
const error = ref("");
const pad = ref<{ getSignature: () => Promise<Blob | null>; clear: () => void } | null>(null);

watch(() => props.target, () => { error.value = ""; });

async function save() {
  if (!props.target || saving.value) return;
  const blob = await pad.value?.getSignature();
  if (!blob) {
    error.value = t("beneficiaries.signatureRequired");
    return;
  }
  saving.value = true;
  try {
    const fd = new FormData();
    fd.append("file", blob, blob instanceof File ? blob.name : "signature.png");
    await api.postFile<Distribution>(`/charities/${props.charityId}/distributions/${props.target.id}/signature`, fd);
    toast.success(t("beneficiaries.signatureSaved"));
    emit("saved");
  } catch (e) {
    toast.error(api.resolveError(e));
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <UiModal :open="!!target" :title="t('beneficiaries.captureSignature')" @close="emit('close')">
    <form v-if="target" class="space-y-v2-12" @submit.prevent="save">
      <p class="text-v2-body-sm text-v2-muted">{{ t(`beneficiaries.aid_${target.aid_type}`) }} · {{ recipient }}</p>
      <BeneficiarySignaturePad ref="pad" :error="error" @change="error = ''" />
      <div class="mt-v2-24 flex justify-end gap-v2-8 border-t border-v2-border pt-v2-16">
        <UiButton variant="outline" type="button" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
        <UiButton type="submit" :loading="saving" data-testid="save-row-signature">
          <Check v-if="!saving" class="size-3.5" /> {{ saving ? t("common.saving") : t("common.save") }}
        </UiButton>
      </div>
    </form>
  </UiModal>
</template>
