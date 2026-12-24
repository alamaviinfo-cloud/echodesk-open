<script setup lang="ts">
import { FEEDBACK_CHANNELS, FEEDBACK_TYPES } from "~/composables/useBeneficiaryFeedback";

/** Records feedback of one beneficiary (today's `POST …/feedback`, recipient locked to that person). */
const props = defineProps<{ open: boolean; charityId: string; beneficiaryId: string }>();
const emit = defineEmits<{ close: []; saved: [] }>();

const { t } = useI18n();
const api = useApi();
const toast = useToast();

const saving = ref(false);
const form = reactive({ type: "complaint", channel: "in_person", message: "", satisfaction: "", is_sensitive: false });
const typeOptions = computed(() => FEEDBACK_TYPES.map((ty) => ({ value: ty, label: t(`beneficiaries.fb_${ty}`) })));
const channelOptions = computed(() => FEEDBACK_CHANNELS.map((ch) => ({ value: ch, label: t(`beneficiaries.ch_${ch}`) })));
const satisfactionOptions = [1, 2, 3, 4, 5].map((n) => ({ value: String(n), label: String(n) }));

watch(() => props.open, (open) => {
  if (open) Object.assign(form, { type: "complaint", channel: "in_person", message: "", satisfaction: "", is_sensitive: false });
});

async function submit() {
  if (!form.message.trim() || saving.value) return;
  saving.value = true;
  try {
    await api.post(`/charities/${props.charityId}/feedback`, {
      type: form.type, channel: form.channel, beneficiary_id: props.beneficiaryId,
      message: form.message.trim(), satisfaction: form.satisfaction ? Number(form.satisfaction) : null,
      contact_name: "", is_sensitive: form.is_sensitive,
    });
    toast.success(t("beneficiaries.feedbackSaved"));
    emit("saved");
  } catch (e) {
    toast.error(api.resolveError(e));
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <UiModal :open="open" :title="t('beneficiaries.addFeedback')" @close="emit('close')">
    <form class="space-y-v2-12" data-testid="feedback-add-form" @submit.prevent="submit">
      <div class="grid grid-cols-1 gap-v2-12 sm:grid-cols-2">
        <UiFormField :label="t('beneficiaries.fbType')"><UiSelect v-model="form.type" :options="typeOptions" /></UiFormField>
        <UiFormField :label="t('beneficiaries.channel')"><UiSelect v-model="form.channel" :options="channelOptions" /></UiFormField>
        <UiFormField :label="t('beneficiaries.satisfaction')"><UiSelect v-model="form.satisfaction" :options="satisfactionOptions" placeholder="—" /></UiFormField>
      </div>
      <UiFormField :label="t('beneficiaries.message')" required><UiTextarea v-model="form.message" :rows="3" /></UiFormField>
      <label class="flex items-center gap-v2-8 text-v2-body"><input v-model="form.is_sensitive" type="checkbox" class="size-4 accent-v2-brand"> {{ t("beneficiaries.sensitive") }}</label>
      <div class="mt-v2-24 flex justify-end gap-v2-8 border-t border-v2-border pt-v2-16">
        <UiButton variant="outline" type="button" @click="emit('close')">{{ t("common.cancel") }}</UiButton>
        <UiButton type="submit" :disabled="!form.message.trim()" :loading="saving" data-testid="feedback-add-save">{{ t("common.save") }}</UiButton>
      </div>
    </form>
  </UiModal>
</template>
